"""PreToolUse guard: GitHub writes go out as the project's account, never as
whichever gh account happens to be active.

The project's account is, in order:
  1. [github] account in the nearest release.toml at or above the cwd;
  2. the owner in a `--repo owner/name` argument, if gh is logged in as owner;
  3. the owner of the cwd's git origin, if gh is logged in as that owner.

A gh write in scope must set that account's token in the same command:
  pwsh:  $env:GH_TOKEN = (gh auth token --user <account>); gh ...
  sh:    GH_TOKEN=$(gh auth token --user <account>) gh ...
and `gh auth switch` is refused outright. Exit 2 blocks the tool call.

Anything this can't work out is let through: a guard that breaks every
command is worse than none.
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import tomllib

WRITES = [
    r"\bgh\s+(issue|pr)\s+(?!list\b|view\b|status\b|diff\b|checks\b)\w+",
    r"\bgh\s+label\s+(create|edit|delete|clone)\b",
    r"\bgh\s+release\s+(create|edit|delete|upload|delete-asset)\b",
    r"\bgh\s+workflow\s+(run|enable|disable)\b",
    r"\bgh\s+run\s+(rerun|cancel|delete)\b",
    r"\bgh\s+repo\s+(edit|create|delete|rename|archive|unarchive)\b",
    r"\bgh\s+(gist|secret|variable)\s+(create|edit|delete|set)\b",
    r"\bgh\s+api\b.*(-X\s*|--method[\s=]+)(POST|PATCH|PUT|DELETE)\b",
    r"\bgh\s+api\b.*\s(-f|-F|--field|--raw-field|--input)\s",
]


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
            try:
                with open(path, "rb") as fh:
                    return tomllib.load(fh).get("github", {}).get("account")
            except (OSError, tomllib.TOMLDecodeError):
                return None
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
    return owner if owner in users else None


def block(msg: str) -> None:
    print("BLOCKED: " + msg, file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    cmd = str((data.get("tool_input") or {}).get("command") or "")
    if not re.search(r"\bgh\s", cmd):
        return
    cwd = pathlib.Path(data.get("cwd") or os.getcwd())
    account = account_for(cmd, cwd)
    if not account:
        return

    use = "$env:GH_TOKEN = (gh auth token --user %s);" % account
    if re.search(r"\bgh\s+auth\s+switch\b", cmd):
        block("never switch gh accounts. Prefix the command with " + use)
    if not any(re.search(w, cmd) for w in WRITES):
        return
    token = r"GH_TOKEN\s*=\s*\$?\(\s*gh\s+auth\s+token\s+--user\s+%s\s*\)" % re.escape(account)
    if re.search(token, cmd):
        return
    block("GitHub writes here must run as %s, not the active gh account."
          " Start the command with: %s (pwsh) or GH_TOKEN=$(gh auth token"
          " --user %s) (sh)." % (account, use, account))


if __name__ == "__main__":
    main()
