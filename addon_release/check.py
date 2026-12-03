"""Run the project's checks, as listed under [check] in release.toml.

A version is a claim that the build works, so bump and release refuse to go on
when a check fails. Each command must exit 0 and, if `pass_text` is set, print
it.
"""

import shlex
import shutil
import subprocess

from . import core


def run(p: core.Project) -> tuple[bool, str]:
    commands = p.check.get("commands", [])
    if not commands:
        return True, ""
    want = p.check.get("pass_text")
    timeout = p.check.get("timeout", 900)
    for cmd in commands:
        args = shlex.split(cmd)
        exe = shutil.which(args[0])
        if not exe:
            return False, "    %s is not on PATH, so '%s' can't run" % (args[0], cmd)
        try:
            done = subprocess.run([exe] + args[1:], cwd=p.root, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "    '%s' did not finish in %d s" % (cmd, timeout)
        out = (done.stdout or "") + (done.stderr or "")
        if done.returncode != 0 or (want and want not in out):
            tail = [ln for ln in out.splitlines() if ln.strip()][-12:]
            return False, "  %s\n%s" % (cmd, "\n".join("    " + ln for ln in tail))
        print("  check passed: %s" % cmd)
    return True, ""
