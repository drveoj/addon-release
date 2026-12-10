"""addon-release: version, notes, checks, packaging, release and Discord for a
WoW addon, driven by the project's release.toml.

    addon-release bump --minor "Line one." "Line two."
    addon-release release --publish
    addon-release announce --dry-run
    addon-release package [folder ...]
    addon-release sync
    addon-release markdown

Numbering is major.minor.build: major for a release with new features, minor
for fixes and small enhancements, build for hotfixes between the two.
"""

import argparse
import datetime
import sys

from . import announce, check, core, notes, package, release, sync


def next_version(cur: str, part: str) -> str:
    parts = (cur.split(".") + ["0", "0"])[:3]
    try:
        major, minor, build = (int(x) for x in parts)
    except ValueError:
        core.fail("version %r is not major.minor.build" % cur)
    if part == "major":
        return "%d.0.0" % (major + 1)
    if part == "minor":
        return "%d.%d.0" % (major, minor + 1)
    return "%d.%d.%d" % (major, minor, build + 1)


def site_list(text: str) -> list[str]:
    """`curseforge,wago` for --skip and --only."""
    names = [s.strip().lower() for s in text.split(",") if s.strip()]
    bad = [s for s in names if s not in release.SKIP_NAMES]
    if bad or not names:
        raise argparse.ArgumentTypeError(
            "%r: the sites are %s" % (text, ", ".join(release.SKIP_NAMES)))
    return names


def bump(args) -> None:
    p = core.load()
    # Checks first, before a byte is written: a version is a claim the build works.
    if not args.dry_run:
        ok, why = check.run(p)
        if not ok and not args.force:
            print("bump: REFUSED - a check failed.\n\n%s\n" % why, file=sys.stderr)
            print("  Fix it, or pass --force if the failure IS the version being"
                  " out of step.", file=sys.stderr)
            sys.exit(1)
        if not ok:
            print("  !! FORCED over a failing check.\n")

    cur = p.version()
    new = next_version(cur, args.part)
    date = args.date or datetime.date.today().isoformat()
    source = p.lua_notes or p.markdown
    print("  %s   %s -> %s" % (p.toc.name, cur, new))
    print("  %s   + entry, %d line%s"
          % (source.name, len(args.notes), "" if len(args.notes) == 1 else "s"))
    # ASCII only: the Windows console here mangles anything else.
    for line in args.notes:
        print("      - %s" % line)
    if args.dry_run:
        print("  (dry run, nothing written)")
        return

    notes.write_toc(p, new)
    notes.add_entry(p, new, date, args.notes)
    print("\nRun the checks once more before you commit.")


def main() -> None:
    ap = argparse.ArgumentParser(prog="addon-release", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("bump", help="bump the version and write the notes")
    part = b.add_mutually_exclusive_group(required=True)
    for name in ("major", "minor", "build"):
        part.add_argument("--" + name, action="store_const", const=name, dest="part")
    b.add_argument("notes", nargs="+", help="one or more note lines, player-facing")
    b.add_argument("--date", help="YYYY-MM-DD (default: today)")
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--force", action="store_true",
                   help="bump over a failing check; only for repairing a .toc and"
                        " notes that disagree")

    r = sub.add_parser("release", help="tag, push, run the release workflow, report")
    where = r.add_mutually_exclusive_group(required=True)
    where.add_argument("--publish", action="store_true",
                       help="also upload to the sites in the .toc and post to Discord")
    where.add_argument("--github-only", action="store_true")
    r.add_argument("--skip-check", action="store_true",
                   help="don't rerun the checks (they ran at bump)")
    # A site still reviewing an earlier file must not get another, so a
    # release can name the sites it leaves out, or the only ones it goes to.
    sites = r.add_mutually_exclusive_group()
    sites.add_argument("--skip", action="append", type=site_list, default=[],
                       metavar="SITES",
                       help="with --publish, leave these sites out: any of %s,"
                            " comma-separated or repeated" % ", ".join(release.SKIP_NAMES))
    sites.add_argument("--only", action="append", type=site_list, default=[],
                       metavar="SITES",
                       help="with --publish, go to these sites and no others"
                            " (discord included only if named)")
    r.add_argument("--again", nargs="?", const="", default=None, metavar="VERSION",
                   help="with --publish, run the workflow again on a version already"
                        " tagged (default: the .toc's), e.g. for a site that was"
                        " waiting; never posts to Discord unless --only names it")

    a = sub.add_parser("announce", help="post the newest notes to Discord")
    a.add_argument("--dry-run", action="store_true")

    k = sub.add_parser("package", help="zip addon folders from the working tree")
    k.add_argument("folders", nargs="*")
    k.add_argument("--out", help="output folder (default: dist beside the addon)")

    sub.add_parser("sync", help="write the release workflow and Discord script")
    sub.add_parser("markdown", help="regenerate CHANGELOG.md from the Lua notes")

    args = ap.parse_args()
    if args.cmd == "bump":
        bump(args)
    elif args.cmd == "release":
        skip = [s for group in args.skip for s in group]
        only = [s for group in args.only for s in group]
        if only:
            skip = [s for s in release.SKIP_NAMES if s not in only]
        release.run(args.publish, args.skip_check, skip, args.again, bool(only))
    elif args.cmd == "announce":
        announce.run(args.dry_run)
    elif args.cmd == "package":
        package.run(args.folders or [str(core.load().root)], args.out)
    elif args.cmd == "sync":
        sync.run()
    elif args.cmd == "markdown":
        notes.render_markdown(core.load())


if __name__ == "__main__":
    main()
