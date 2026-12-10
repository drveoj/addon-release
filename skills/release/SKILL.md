---
name: release
description: Cut and publish a release of a WoW addon that has a release.toml (addon-release). Use when the user asks to release, publish, bump the version, write release notes, or announce a version.
---

# Releasing an addon with addon-release

The project's `release.toml` holds everything specific to it. Read it first:
the addon name, the .toc, where the notes live, the checks, the GitHub repo and
account, and the Discord text.

## Hard rules

- **Every gh call runs as the account in `[github] account`.** Start each gh
  write with `$env:GH_TOKEN = (gh auth token --user <account>);` (pwsh). Never
  run `gh auth switch`, and never post as any other account.
  `addon-release release` does this itself. The plugin's guard hook blocks any
  gh command that isn't a known read and leaves the token out, and it blocks
  when it can't tell the account. If it blocks a command, add the prefix or name
  the account; don't look for a way around it.
- **Public text needs the user's approval before it goes out.** That covers
  release notes, issue text, comments, and the Discord heading and footer.
  Write them in the user's plain voice and show them first. A first release
  wants release copy, not a changelog: `[discord.once]` (`version`, `text`)
  replaces the heading and notes for that one version.
- **Name the sites before an upload.** `--publish` goes to every site with an
  id in the .toc (X-Curse-Project-ID, X-Wago-ID, X-WoWI-ID), plus Discord when
  release.toml has `[discord]`. Say so, and use `--publish` only when the user
  has asked to publish. Otherwise use `--github-only`. `--skip curseforge`
  (or `wago`, `wowi`, `discord`; comma-separated or repeated) leaves sites
  out, e.g. one still reviewing an earlier file; `--only wago,wowi` is the
  mirror, naming the only sites, and posts to Discord only if it names
  `discord`. When the waiting site is ready, `release --publish --again --only
  curseforge` sends it the version already released: no bump, no tag, no
  GitHub release, no second Discord post. --again runs the workflow file as it
  was at that tag.
- **Never hand-edit the version or the notes files.** `bump` writes the .toc
  and the notes together. To change the notes of a version that hasn't been
  released, edit that entry in the notes source. If that's the Lua file, run
  `addon-release markdown` afterwards.

## Steps

1. **Is everything committed and are the checks passing?** Run the commands
   under `[check]` in release.toml.
2. **Draft the notes.** Read the commits and closed issues since the last tag
   (`git describe --tags --abbrev=0`). Write one line per change the player
   would notice, in the present tense, starting "New:" or "Fixed:". Put
   "(WoW Forever)" or similar after "Fixed" when a fix is for one client only.
   The first lines are the ones players see first, so lead with the biggest
   change. Choose `--major` for new features, `--minor` for fixes and small
   enhancements, or `--build` for a hotfix. Show the draft and wait for
   approval.
3. **Bump.** Run `addon-release bump --minor "line" "line" ...`. It runs the
   checks first and refuses if one fails. Run the checks again afterwards.
4. **Commit.** Use the message `Release X.Y.Z` and stage only the .toc, the
   notes file and CHANGELOG.md.
5. **Release.** Run `addon-release release --publish` or
   `addon-release release --github-only`. It refuses a dirty tree, a version
   that's already tagged, or notes that don't match the .toc. It tags on the
   bump commit, pushes the branch and the tag, runs the workflow on the tag,
   waits, and prints each "Uploading ... Success!" line from the log.
6. **Report what actually happened.** List which sites show "Success!", plus
   the GitHub release link. If a site is missing from the log, say so.

## If `addon-release` isn't found

Install it with `uv tool install git+https://github.com/drveoj/addon-release`,
or use `python -m addon_release` if it was installed with pip.

## Setting up a new project

1. Copy `release.example.toml` from the addon-release repo to the project root
   as `release.toml`, and fill it in.
2. Run `addon-release sync` and commit the `.github/workflows/release.yml` it
   writes. That file calls the shared workflow in drveoj/addon-release. Run
   `sync` again when release.toml changes.
3. In `.pkgmeta`, add `release.toml` to the ignore list (`.github` should
   already be on it). Also set `manual-changelog` to CHANGELOG.md, so the
   release page shows the notes rather than the git log.
4. In the GitHub repo's settings, add the secrets for the sites in use:
   `CF_API_KEY`, `WOWI_API_KEY`, `WAGO_API_KEY` and `DISCORD_WEBHOOK`. A
   missing secret reads as empty, and the packager skips that site without
   failing.
5. Add the site ids to the .toc.
6. Run `addon-release announce --dry-run` to see the Discord post.
