"""PreToolUse guard: GitHub writes go out as the project's account, never as
whichever gh account happens to be active.

The project's account is, in order:
  1. [github] account in the nearest release.toml at or above the cwd;
  2. the owner in a `--repo owner/name` argument, if gh is logged in as owner;
  3. the owner of the cwd's git origin, if gh is logged in as that owner;
  4. the GH_GUARD_ACCOUNT environment variable.

Any gh command that isn't a known read must set that account's token in the
same command:
  pwsh:  $env:GH_TOKEN = (gh auth token --user <account>); gh ...
  sh:    GH_TOKEN=$(gh auth token --user <account>) gh ...
and `gh auth switch` is refused outright. Exit 2 blocks the tool call.

This fails closed: no account, bad input or an error blocks a gh write.
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import tomllib

# Known reads. Every other gh command counts as a write.
ANY = None
READS = {
    "issue": {"list", "view", "status"},
    "pr": {"list", "view", "status", "diff", "checks", "checkout"},
    "release": {"list", "view", "download"},
    "run": {"list", "view", "watch", "download"},
    "workflow": {"list", "view"},
    "repo": {"list", "view", "clone"},
    "label": {"list"},
    "gist": {"list", "view", "clone"},
    "secret": {"list"},
    "variable": {"list", "get"},
    "cache": {"list"},
    "auth": {"status", "token", "git-credential"},
    "search": ANY, "browse": ANY, "status": ANY, "help": ANY,
    "version": ANY, "completion": ANY,
}
# gh where a shell would run it: at the start, or after ; & | ( { $( or a newline.
GH_CALL = re.compile(r"(?:^|[;&|({\n]|\$\(|\)\s)\s*gh(?:\.exe)?\s+(\S+)(?:\s+(\S+))?")
API_WRITE = re.compile(r"(-X\s*|--method[\s=]+)(POST|PATCH|PUT|DELETE)\b"
                       r"|\s(-f|-F|--field|--raw-field|--input)\s")


def is_write(cmd: str) -> bool:
    for m in GH_CALL.finditer(cmd):
        top, verb = m.group(1), m.group(2) or ""
        if top.startswith("-") or verb in ("-h", "--help"):
            continue
        if top == "api":
            if API_WRITE.search(cmd, m.end(1)):
                return True
            continue
        allowed = READS.get(top, set())
        if allowed is ANY or verb in allowed:
            continue
        return True
    return False


def gh_users() -> set[str]:
    """Accounts gh is logged in as, from its hosts.yml."""
    base = os.environ.get("GH_CONFIG_DIR")
    if not base:
        if os.name == "nt":
            base = os.path.join(os.environ.get("APPDATA", ""), "GitHub CLI")
        else:
            base = os.path.join(os.environ.get("XDG_CONFIG_HOME")
                                or os.path.expanduser("~/.config"), "gh")
    try:
        text = pathlib.Path(base, "hosts.yml").read_text(encoding="utf-8")
    except OSError:
        return set()
    users, inside = set(), None
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        if line.strip() == "users:":
            inside = indent
        elif inside is not None and indent > inside and line.strip().endswith(":"):
            users.add(line.strip()[:-1])
        elif inside is not None and indent <= inside:
            inside = None
    return users


def release_account(cwd: pathlib.Path) -> str | None:
    for d in [cwd, *cwd.parents]:
        path = d / "release.toml"
        if path.is_file():
            with open(path, "rb") as fh:
                return tomllib.load(fh).get("github", {}).get("account")
    return None


def origin_owner(cwd: pathlib.Path) -> str | None:
    try:
        url = subprocess.run(["git", "-C", str(cwd), "remote", "get-url", "origin"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"github\.com[:/]([^/]+)/", url)
    return m.group(1) if m else None


def account_for(cmd: str, cwd: pathlib.Path) -> str | None:
    account = release_account(cwd)
    if account:
        return account
    users = gh_users()
    m = re.search(r"(?:--repo|-R)[\s=]+([\w.-]+)/", cmd)
    if m and m.group(1) in users:
        return m.group(1)
    owner = origin_owner(cwd)
    if owner in users:
        return owner
    return os.environ.get("GH_GUARD_ACCOUNT") or None


def block(msg: str) -> None:
    print("BLOCKED: " + msg, file=sys.stderr)
    sys.exit(2)


def main() -> None:
    data = json.load(sys.stdin)
    cmd = str((data.get("tool_input") or {}).get("command") or "")
    if re.search(r"\bgh\s+auth\s+switch\b", cmd):
        block("never switch gh accounts. Set GH_TOKEN from"
              " `gh auth token --user <account>` in the command instead.")
    if not is_write(cmd):
        return
    cwd = pathlib.Path(data.get("cwd") or os.getcwd())
    account = account_for(cmd, cwd)
    if not account:
        block("can't tell which gh account this GitHub write should use. Set"
              " [github] account in release.toml, or GH_GUARD_ACCOUNT in the"
              " environment.")
    token = r"GH_TOKEN\s*=\s*\$?\(\s*gh\s+auth\s+token\s+--user\s+%s\s*\)" % re.escape(account)
    if re.search(token, cmd):
        return
    block("GitHub writes here must run as %s, not the active gh account."
          " Start the command with: $env:GH_TOKEN = (gh auth token --user %s);"
          " (pwsh) or GH_TOKEN=$(gh auth token --user %s) (sh)."
          % (account, account, account))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        block("the gh guard failed (%s: %s), so the command is held."
              % (type(e).__name__, e))
