"""Read the git state of the run's checkout and compute where checkpoints live.

Ledger rows: hard-gate (checkout fingerprint), resolve-checkpoint-dir, gather-state.
Inputs (env): INPUTS_STATE_ROOT (optional gstack state root). Output: one JSON object on stdout.

Slug: the gstack-slug helper when it is on PATH, else the same rules in Python
(slug cache, then origin owner-repo, then folder name). State root: the input, else
the gstack-paths helper when it is on PATH, else GSTACK_HOME, else ~/.gstack.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SAFE = re.compile(r"[^A-Za-z0-9._-]")


def git(*args: str) -> str:
    p = subprocess.run(["git", *args], capture_output=True, text=True)
    return p.stdout.rstrip("\n")  # keep leading spaces: status columns


def helper_value(name: str, key: str) -> str:
    """Run a gstack helper from PATH and read KEY=value from its output; empty when absent."""
    exe = shutil.which(name)
    if not exe:
        return ""
    p = subprocess.run([exe], capture_output=True, text=True)
    if p.returncode != 0:
        print(f"{name} failed ({p.returncode}); using the fallback", file=sys.stderr)
        return ""
    m = re.search(rf"^{key}=(.*)$", p.stdout, re.M)
    return m.group(1).strip() if m else ""


def slug_fallback(cwd: Path) -> str:
    """Same result as gstack-slug run in cwd; also refreshes its cache like gstack-slug does."""
    cache_dir = Path.home() / ".gstack" / "slug-cache"
    cache_file = cache_dir / str(cwd).replace("/", "_")
    slug = cache_file.read_text() if cache_file.is_file() else ""
    if not slug:
        remote = git("remote", "get-url", "origin")
        if remote:
            m = re.match(r".*[:/]([^/]*/[^/]*)\.git$", remote) or re.match(r".*[:/]([^/]*/[^/]*)$", remote)
            slug = SAFE.sub("", (m.group(1) if m else remote).replace("/", "-"))
    slug = SAFE.sub("", slug or SAFE.sub("", cwd.name))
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


def state_root() -> str:
    return (os.environ.get("INPUTS_STATE_ROOT", "").strip()
            or helper_value("gstack-paths", "GSTACK_STATE_ROOT")
            or os.environ.get("GSTACK_HOME", "").strip()
            or str(Path.home() / ".gstack"))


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


def fingerprint(top: str, skip_dir: str) -> str:
    """Hash of HEAD, the tracked diff and the untracked files (path, size, mtime).
    Files under skip_dir (the checkpoint folder) are left out, so the save itself does not count."""
    h = hashlib.sha256()
    h.update(git("rev-parse", "HEAD").encode())
    h.update(subprocess.run(["git", "diff", "HEAD", "--binary"], capture_output=True).stdout)
    skip = Path(skip_dir).resolve()
    for rel in sorted(git("ls-files", "--others", "--exclude-standard").splitlines()):
        p = (Path(top) / rel).resolve()
        if p == skip or skip in p.parents:
            continue
        try:
            st = p.stat()
            h.update(f"{rel}\0{st.st_size}\0{st.st_mtime_ns}\n".encode())
        except OSError:
            h.update(f"{rel}\0gone\n".encode())
    return h.hexdigest()


def main() -> int:
    top = git("rev-parse", "--show-toplevel")
    if not top:
        print("not a git repository: context-save needs a git checkout (run with --no-worktree in the repo's project)", file=sys.stderr)
        return 1
    cwd = Path(os.getcwd())
    slug = SAFE.sub("", helper_value("gstack-slug", "SLUG")) or slug_fallback(cwd)
    if not slug:
        print("could not compute a project slug", file=sys.stderr)
        return 1
    checkpoint_dir = str(Path(state_root()) / "projects" / slug / "checkpoints")
    out = {
        "branch": git("rev-parse", "--abbrev-ref", "HEAD") or "unknown",
        "repo_root": top,
        "slug": slug,
        "status_short": git("status", "--short"),
        "files_modified": modified_files(),
        "diff_stat": git("diff", "--stat"),
        "staged_diff_stat": git("diff", "--cached", "--stat"),
        "recent_log": git("log", "--oneline", "-10"),
        "checkpoint_dir": checkpoint_dir,
        "checkout_fingerprint": fingerprint(top, checkpoint_dir),
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
