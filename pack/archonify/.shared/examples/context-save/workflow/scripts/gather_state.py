"""Read the git state of the run's checkout and compute where checkpoints live.

Inputs (env): INPUTS_STATE_ROOT. Output: one JSON object on stdout.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.rstrip("\n")  # keep leading spaces: status columns


def slug_for(top: Path) -> str:
    # shortcut: mirrors gstack-slug for the common cases (owner-repo from origin, else folder name); upgrade if gstack-slug ships again
    remote = git("remote", "get-url", "origin")
    m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?$", remote)
    raw = f"{m.group(1)}-{m.group(2)}" if m else top.name
    return re.sub(r"[^A-Za-z0-9._-]", "-", raw)


def main() -> int:
    top = git("rev-parse", "--show-toplevel")
    if not top:
        print("not a git repository: context-save needs a git checkout", file=sys.stderr)
        return 1
    state_root = os.environ.get("INPUTS_STATE_ROOT") or str(Path.home() / ".gstack")
    status = git("status", "--short")
    every_file = git("status", "--short", "--untracked-files=all")
    files = sorted({line[3:].split(" -> ")[-1] for line in every_file.splitlines() if line.strip()})
    out = {
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "repo_root": top,
        "status_short": status,
        "files_modified": files,
        "diff_stat": git("diff", "--stat"),
        "staged_stat": git("diff", "--cached", "--stat"),
        "log": git("log", "--oneline", "-10"),
        "checkpoint_dir": str(Path(state_root) / "projects" / slug_for(Path(top)) / "checkpoints"),
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
