"""Zip an addon folder the way CurseForge wants it, from the working tree.

    addon-release package                       the project this is run in
    addon-release package E:\\src\\veoj\\Lattice-Packs\\Lattice_IFEC_Vanilla

For a first upload by hand: CurseForge won't moderate a project until a file
has been uploaded, and won't take an API upload until it is moderated. Releases
otherwise come from the workflow and BigWigsMods/packager.

This doesn't replace the packager: it doesn't rewrite @project-version@, strip
@debug@ blocks or fill @localization@. It builds from the working tree where the
packager builds from a git checkout, so anything git ignores but is on disk must
also be in .pkgmeta's ignore list, or it ships here and not there.
"""

import os
import re
import sys
import zipfile

# Never shipped, whatever .pkgmeta says.
ALWAYS = {
    ".git", ".github", ".claude", ".gitignore", ".gitattributes",
    ".pkgmeta", "pack.json", "release.toml", "__pycache__", ".DS_Store",
    "Thumbs.db", "desktop.ini",
}

# CurseForge's web uploader refuses anything bigger.
CURSE_LIMIT = 200 * 1048576


def pkgmeta(folder):
    """`package-as` and `ignore` from the folder's .pkgmeta, read by hand: two
    keys aren't worth a YAML dependency."""
    name, ignore = os.path.basename(folder.rstrip("\\/")), set()
    path = os.path.join(folder, ".pkgmeta")
    if not os.path.isfile(path):
        return name, ignore
    in_ignore = False
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip().startswith("#") or not line.strip():
                continue
            m = re.match(r"package-as:\s*(\S+)", line)
            if m:
                name, in_ignore = m.group(1), False
                continue
            if re.match(r"ignore:\s*$", line.strip()):
                in_ignore = True
                continue
            m = re.match(r"\s+-\s*(\S+)", line)
            if in_ignore and m:
                ignore.add(m.group(1).strip("/\\").replace("\\", "/"))
                continue
            if not line[:1].isspace():
                in_ignore = False
    return name, ignore


def join(rel, name):
    return name if not rel else rel + "/" + name


def ignored(rel, drop):
    """A bare name (`Tools`) matches anywhere; a path (`Media/Screenshots`)
    matches only from the addon root."""
    parts = rel.split("/")
    if parts[-1] in drop:
        return True
    return any("/".join(parts[:i + 1]) in drop for i in range(len(parts)))


def build(folder, out_dir):
    folder = os.path.abspath(folder)
    name, ignore = pkgmeta(folder)
    drop = ALWAYS | ignore

    toc = os.path.join(folder, name + ".toc")
    if not os.path.isfile(toc):
        sys.exit("no %s.toc in %s - is that an addon folder?" % (name, folder))
    version = "0.0.0"
    with open(toc, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"##\s*Version:\s*(\S+)", line)
            if m:
                version = m.group(1)
                break

    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "%s-%s.zip" % (name, version))

    files, raw = [], 0
    for root, dirs, names in os.walk(folder):
        rel = os.path.relpath(root, folder).replace("\\", "/")
        rel = "" if rel == "." else rel
        dirs[:] = sorted(d for d in dirs if not ignored(join(rel, d), drop))
        for f in sorted(names):
            if ignored(join(rel, f), drop):
                continue
            full = os.path.join(root, f)
            files.append(full)
            raw += os.path.getsize(full)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for full in files:
            arc = os.path.join(name, os.path.relpath(full, folder))
            z.write(full, arc.replace("\\", "/"))

    size = os.path.getsize(out)
    print("  %s" % out)
    print("  %s %s - %d files, %.1f MB packed (%.1f MB on disk)"
          % (name, version, len(files), size / 1048576.0, raw / 1048576.0))
    if size > CURSE_LIMIT:
        print("  !! over CurseForge's 200 MB limit for a single file")
    return out


def run(folders, out_dir):
    for folder in folders:
        build(folder, out_dir or os.environ.get("ADDON_RELEASE_DIST")
              or os.path.join(os.path.dirname(os.path.abspath(folder)), "dist"))
