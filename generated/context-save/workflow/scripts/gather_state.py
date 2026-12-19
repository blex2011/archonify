"""Read the git state of the run's checkout and compute where checkpoints live.

Mirrors gstack-slug (slug cache, then origin owner-repo, then folder name) and
gstack-paths (the wrapper passes ${GSTACK_HOME:-~/.gstack}) so context-restore finds the files.
Inputs (env): INPUTS_STATE_ROOT. Output: one JSON object on stdout.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SAFE = re.compile(r"[^A-Za-z0-9._-]")


def git(*args: str) -> str:
    p = subprocess.run(["git", *args], capture_output=True, text=True)
    return p.stdout.rstrip("\n")  # keep leading spaces: status columns


def slug_for(cwd: Path) -> str:
    """Same result as gstack-slug run in cwd; also refreshes its cache like gstack-slug does."""
    cache_dir = Path.home() / ".gstack" / "slug-cache"
    cache_file = cache_dir / str(cwd).replace("/", "_")
    slug = cache_file.read_text() if cache_file.is_file() else ""
    if not slug:
        remote = git("remote", "get-url", "origin")
        if remote:
            m = re.match(r".*[:/]([^/]*/[^/]*)\.git$", remote) or re.match(r".*[:/]([^/]*/[^/]*)$", remote)
            raw = (m.group(1) if m else remote).replace("/", "-")
            slug = SAFE.sub("", raw)
    slug = SAFE.sub("", slug or cwd.name)
    if slug:
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".slug-", dir=cache_dir)
            with os.fdopen(fd, "w") as f:
                f.write(slug)
            os.replace(tmp, cache_file)
        except OSError as e:
            print(f"slug cache not written: {e}", file=sys.stderr)
    return slug


def modified_files() -> list:
    """Paths from git status (staged, unstaged, untracked), relative to the repo root."""
    raw = subprocess.run(["git", "status", "--porcelain", "-z"], capture_output=True, text=True).stdout
    parts, files, i = raw.split("\0"), [], 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        files.append(entry[3:])
        if entry[0] in "RC":
            i += 1  # skip the rename/copy source path
    return sorted(set(files))


def main() -> int:
    top = git("rev-parse", "--show-toplevel")
    if not top:
        print("not a git repository: context-save needs a git checkout (run with --cwd <repo> --no-worktree)", file=sys.stderr)
        return 1
    state_root = os.environ.get("INPUTS_STATE_ROOT") or str(Path.home() / ".gstack")
    slug = slug_for(Path(os.getcwd()))
    if not slug:
        print("could not compute a project slug", file=sys.stderr)
        return 1
    out = {
        "branch": git("rev-parse", "--abbrev-ref", "HEAD") or "unknown",
        "repo_root": top,
        "slug": slug,
        "status_short": git("status", "--short"),
        "files_modified": modified_files(),
        "diff_stat": git("diff", "--stat"),
        "staged_diff_stat": git("diff", "--cached", "--stat"),
        "recent_log": git("log", "--oneline", "-10"),
        "checkpoint_dir": str(Path(state_root) / "projects" / slug / "checkpoints"),
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
