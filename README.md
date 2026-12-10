# addon-release

Version, release notes, checks, packaging, release and Discord announcements
for WoW addons. Each addon describes itself in a `release.toml`; this does the
rest. Taken out of Lattice, where it started.

## Setting up a new machine

### Prerequisites

| Tool | Why | Install |
|---|---|---|
| git | tagging and pushing | https://git-scm.com |
| Python 3.11+ | the tool itself (standard library only) | https://www.python.org |
| [uv](https://docs.astral.sh/uv/) | installs `addon-release` onto PATH | Windows: `winget install astral-sh.uv`<br>Mac/Linux: `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [GitHub CLI](https://cli.github.com) (`gh`) | runs the release workflow | Windows: `winget install GitHub.cli`<br>Mac: `brew install gh` |
| Your project's checks | `bump` and `release` run them first | e.g. LuaJIT on PATH for a Lua harness |

### Steps

1. Log gh in as the account named in each project's `[github] account`:
   `gh auth login`. It doesn't have to be the active account; `release` asks gh
   for that account's token by name.
   So that a plain `git push` also goes out as that account, give git a helper
   for that account's repos (replace `ACCOUNT` both times):
   ```
   git config --global --add credential.https://github.com/ACCOUNT.helper ""
   git config --global --add credential.https://github.com/ACCOUNT.helper '!f() { test "$1" = get && gh auth token -u ACCOUNT | sed s/^/password=/ && echo username=ACCOUNT; }; f'
   ```
   Without it git uses the active gh account, and GitHub refuses the push.
2. Install the tool:
   ```
   uv tool install git+https://github.com/drveoj/addon-release
   ```
   This puts `addon-release` in `~/.local/bin`. If the command isn't found
   afterwards, run `uv tool update-shell` once and open a new terminal.
3. For the Claude Code `/release` skill, run these one at a time:
   ```
   /plugin marketplace add drveoj/addon-release
   /plugin install addon-release@drveoj
   ```

The plugin also installs a guard hook (`hooks/gh_guard.py`, run with uv). Any gh
command that isn't a known read must set the project's account token in the
same command, and `gh auth switch` is always blocked. The project's account
comes from `[github] account` in release.toml, or else from a `--repo owner/...`
argument or the git origin's owner when gh is logged in as that owner, or else
the `GH_GUARD_ACCOUNT` environment variable. The guard fails closed: if it can't
tell the account, it blocks the write. If uv is missing, or the hook errors or
times out, it blocks every shell command until that's fixed, so install uv
before the plugin.

Updates: `uv tool upgrade addon-release`. Working on the tool itself: clone it
and `uv tool install -e path/to/addon-release`, so edits take effect at once.

Without uv, `pipx install git+https://github.com/drveoj/addon-release` does the
same job. Plain `pip install` works too, but its Scripts folder often isn't on
PATH; `python -m addon_release` runs it either way.

The shared workflow doesn't depend on any of this: GitHub runs it from this
repo's `main`.

## Use

```
addon-release bump --minor "New: ..." "Fixed: ..."   # runs the checks, then writes the .toc and notes
addon-release release --publish                      # tag, push, run the workflow, report each site
addon-release release --github-only                  # the GitHub release only
addon-release release --publish --skip curseforge    # publish, but leave a site out
addon-release release --publish --only wago,wowi     # these sites only: no Discord post
addon-release release --publish --again --only curseforge  # the released version, to a site that was waiting
addon-release announce --dry-run                     # show the Discord post
addon-release package [folder ...]                   # zip from the working tree, for a first upload by hand
addon-release sync                                   # write the project's release workflow
addon-release markdown                               # regenerate CHANGELOG.md after editing the Lua notes
```

## New project

1. Copy `release.example.toml` to the addon's root as `release.toml` and fill it in.
2. Run `addon-release sync` and commit what it writes.
3. In `.pkgmeta`, add `release.toml` to the ignore list, and point the release
   notes at CHANGELOG.md:
   ```yaml
   manual-changelog:
       filename: CHANGELOG.md
       markup-type: markdown
   ```
4. Add the repo secrets for the sites you use: `CF_API_KEY`, `WOWI_API_KEY`,
   `WAGO_API_KEY`, and `DISCORD_WEBHOOK`.
5. Put the site ids in the .toc: `X-Curse-Project-ID`, `X-Wago-ID`, `X-WoWI-ID`.

## The workflow

`.github/workflows/release.yml` here does the packaging, uploads and Discord
post. Each project has a short caller, written by `sync`, that runs it from
`@main` with `secrets: inherit`, so a fix here reaches every project on its next
release. Run `sync` again only when release.toml changes.

An addon that is built before it is packaged sets `lfs`, `build` and `ship`
under `[workflow]` (see `release.example.toml`). The packager copies only what
git tracks, so the workflow commits the built files in its own checkout, never
pushed, and moves the tag onto that commit there.

## Things learned the hard way

- **Run the workflow on the tag.** On a branch the packager names the build
  from `git describe` and uploads an alpha.
- **Uploads are off unless asked for.** Without `publish`, the site tokens are
  passed empty and the packager skips those sites.
- **A missing secret is an empty string.** The packager reads `WOWI_API_TOKEN`
  and `WAGO_API_TOKEN`. A misnamed secret gives a green run that skipped the
  site.
- **Release notes come from CHANGELOG.md**, not from the git log. The packager's
  default is every commit since the previous tag, which once passed GitHub's
  125,000-character limit.
- **`package` builds from the working tree, and the packager from a checkout.**
  Anything git ignores but is on disk has to be in `.pkgmeta`'s ignore list too.
