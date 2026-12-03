"""Tag the bumped version, push it, run the release workflow and report.

    addon-release release --publish        GitHub, CurseForge, Wago, WoWInterface, Discord
    addon-release release --github-only    the GitHub release and nothing else

One of the two is required: an upload is public and is followed up on, so it is
never a default. Every gh and git call runs with the token of the account in
[github] account, never the active gh account.
"""

import calendar
import json
import os
import re
import subprocess
import time

from . import check, core

# .toc field for each site the packager uploads to.
SITES = [
    ("CurseForge", "X-Curse-Project-ID"),
    ("Wago", "X-Wago-ID"),
    ("WoWInterface", "X-WoWI-ID"),
]


def sh(args, env=None, capture=True) -> str:
    done = subprocess.run(args, capture_output=capture, text=True, env=env,
                          encoding="utf-8", errors="replace")
    if done.returncode != 0:
        core.fail("%s failed:\n%s" % (" ".join(args), (done.stderr or done.stdout or "").strip()))
    return (done.stdout or "").strip() if capture else ""


def gh_env(p: core.Project) -> dict:
    account = p.github.get("account") or core.fail("release.toml has no [github] account")
    env = dict(os.environ)
    env["GH_TOKEN"] = sh(["gh", "auth", "token", "--user", account])
    return env


def ready(p: core.Project, version: str) -> None:
    """Refuse anything but a clean, bumped tree that hasn't been tagged yet."""
    os.chdir(p.root)
    if sh(["git", "status", "--porcelain"]):
        core.fail("the working tree isn't clean; commit the bump first")
    entries = p.entries()
    if not entries or entries[0][0] != version:
        core.fail("the newest changelog entry is not %s" % version)
    if sh(["git", "tag", "--list", "v" + version]):
        core.fail("v%s is already tagged" % version)


def sites(p: core.Project, publish: bool) -> list[str]:
    out = ["GitHub release"]
    if publish:
        for site, field in SITES:
            if p.toc_field(field):
                out.append(site)
        if p.discord:
            out.append("Discord")
    return out


def find_run(p, env, tag: str, after: float) -> str:
    wf = p.workflow.get("file", "release.yml")
    for _ in range(30):
        runs = json.loads(sh(["gh", "run", "list", "--repo", p.github["repo"],
                              "--workflow", wf, "--branch", tag, "--limit", "5",
                              "--json", "databaseId,createdAt"], env))
        for r in runs:
            created = calendar.timegm(time.strptime(r["createdAt"], "%Y-%m-%dT%H:%M:%SZ"))
            if created >= after - 60:
                return str(r["databaseId"])
        time.sleep(2)
    core.fail("the workflow run for %s never appeared" % tag)


def report(p, env, run_id: str) -> None:
    log = sh(["gh", "run", "view", run_id, "--repo", p.github["repo"], "--log"], env)
    lines = [re.sub(r"^.*?Z ", "", ln) for ln in log.splitlines()]
    for i, ln in enumerate(lines):
        if ln.strip() == "Success!" and i and lines[i - 1].startswith("Uploading"):
            print("  " + lines[i - 1] + "  Success!")
        elif ln.startswith("Uploading") and ln.endswith("Success!"):
            print("  " + ln)
        elif ln.startswith("announce: posted"):
            print("  Discord: " + ln)


def run(publish: bool, skip_check: bool) -> None:
    p = core.load()
    version = p.version()
    tag = "v" + version
    ready(p, version)

    if not skip_check:
        ok, why = check.run(p)
        if not ok:
            core.fail("a check failed, nothing was tagged:\n" + why)

    print("  %s %s will go to: %s" % (p.name, version, ", ".join(sites(p, publish))))
    env = gh_env(p)
    branch = p.github.get("branch", "main")
    sh(["git", "tag", tag])
    sh(["git", "push", "-q", "origin", branch], env)
    sh(["git", "push", "-q", "origin", tag], env)

    started = time.time()
    sh(["gh", "workflow", "run", p.workflow.get("file", "release.yml"),
        "--repo", p.github["repo"], "--ref", tag,
        "-f", "publish=%s" % ("true" if publish else "false")], env)
    run_id = find_run(p, env, tag, started)
    print("  https://github.com/%s/actions/runs/%s" % (p.github["repo"], run_id))

    done = subprocess.run(["gh", "run", "watch", run_id, "--repo", p.github["repo"],
                           "--exit-status"], env=env, capture_output=True)
    report(p, env, run_id)
    if done.returncode != 0:
        core.fail("the release run failed; see the link above")
    print("  done: https://github.com/%s/releases/tag/%s" % (p.github["repo"], tag))
