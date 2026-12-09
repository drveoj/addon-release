"""Release notes: the optional in-game Lua file, and CHANGELOG.md.

With `lua_notes` set, the Lua file is the source and CHANGELOG.md is rendered
from it. Without it, CHANGELOG.md is the source and is edited in place.

Bytes in, bytes out for the .toc and the Lua file: a CRLF file keeps its
endings on every line this did not touch.
"""

import re

from . import core


def lua_entries(p: core.Project) -> list[tuple[str, str, list[str]]]:
    data = p.lua_notes.read_text(encoding="utf-8")
    entries = re.findall(
        r'\{\s*version\s*=\s*"([^"]+)",\s*date\s*=\s*"([^"]+)",'
        r'\s*lines\s*=\s*\{(.*?)\n\t\t\},',
        data, re.S)
    return [(version, date,
             [line.replace('\\"', '"').replace("\\\\", "\\")
              for line in re.findall(r'"((?:[^"\\]|\\.)*)"', body)])
            for version, date, body in entries]


def write_markdown(p: core.Project, entries) -> None:
    out = ["# " + p.name, ""]
    for version, date, lines in entries:
        out += ["## %s - %s" % (version, date), ""]
        out += ["- " + line for line in lines]
        out.append("")
    p.markdown.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8", newline="\n")


def render_markdown(p: core.Project) -> None:
    """Regenerate CHANGELOG.md from the Lua notes (after a hand edit there)."""
    if not p.lua_notes:
        core.fail("no lua_notes in release.toml; CHANGELOG.md is the source")
    write_markdown(p, lua_entries(p))


def write_toc(p: core.Project, new: str) -> None:
    data, n = core.VERSION_RE.subn(
        lambda m: m.group(1) + new.encode("ascii"), p.toc.read_bytes(), count=1)
    if n != 1:
        core.fail("could not rewrite the version line in %s" % p.toc)
    p.toc.write_bytes(data)
    if p.version_json:
        # The first "version" key: pack.json's own, at the top.
        data, n = core.JSON_VERSION_RE.subn(
            lambda m: m.group(1) + new.encode("ascii") + m.group(3),
            p.version_json.read_bytes(), count=1)
        if n != 1:
            core.fail('could not rewrite "version" in %s' % p.version_json)
        p.version_json.write_bytes(data)


def add_lua_entry(p: core.Project, new: str, date: str, lines: list[str]) -> None:
    data = p.lua_notes.read_bytes()
    anchor = p.lua_anchor.encode("utf-8")
    crlf, lf = anchor + b"\r\n", anchor + b"\n"
    if crlf in data:
        anchor, eol = crlf, b"\r\n"
    elif lf in data:
        anchor, eol = lf, b"\n"
    else:
        core.fail("no '%s' line in %s" % (p.lua_anchor, p.lua_notes))

    body = [b"\t{", b"\t\tversion = \"%s\"," % new.encode("ascii"),
            b"\t\tdate    = \"%s\"," % date.encode("ascii"),
            b"\t\tlines   = {"]
    for line in lines:
        esc = line.replace("\\", "\\\\").replace('"', '\\"')
        body.append(b"\t\t\t\"%s\"," % esc.encode("utf-8"))
    body += [b"\t\t},", b"\t},"]
    p.lua_notes.write_bytes(data.replace(anchor, anchor + eol.join(body) + eol, 1))


def add_entry(p: core.Project, new: str, date: str, lines: list[str]) -> None:
    if p.lua_notes:
        add_lua_entry(p, new, date, lines)
        write_markdown(p, lua_entries(p))
    else:
        write_markdown(p, [(new, date, lines)] + p.entries())
