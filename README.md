# addon-release

Version, release notes, checks, packaging, release and Discord announcements
for WoW addons. Each addon describes itself in a `release.toml`; this does the
rest. Taken out of Lattice, where it started.

## Install

With [uv](https://docs.astral.sh/uv/), which puts `addon-release` in
`~/.local/bin` (run `uv tool update-shell` once if that isn't on PATH):

```
uv tool install git+https://github.com/drveoj/addon-release
uv tool upgrade addon-release                     # later, for updates
uv tool install -e path/to/addon-release          # working on the tool itself
```

Without uv, `pipx install git+https://github.com/drveoj/addon-release` does the
same. Plain `pip install` works, but its Scripts folder often isn't on PATH;
`python -m addon_release` runs it either way.

For the Claude Code `/release` skill:

```
/plugin marketplace add drveoj/addon-release
/plugin install addon-release@drveoj
```

## Use

```
addon-release bump --minor "New: ..." "Fixed: ..."   # runs the checks, then writes the .toc and notes
addon-release release --publish                      # tag, push, run the workflow, report each site
addon-release release --github-only                  # the GitHub release only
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
