"""Final gate: the checkpoint file matches the format context-restore reads, and the rules held.

Ledger rows: confirm, important-rules, and the check half of hard-gate.
Inputs (env): INPUTS_STATE (gather_state JSON), INPUTS_WRITTEN (write_checkpoint JSON).
Exit 0 and print the CONTEXT SAVED block, or exit 1 and name every failed check on stderr.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SECTIONS = ["## Working on:", "### Summary", "### Decisions Made", "### Remaining Work", "### Notes"]
BAR = "═" * 40


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.rstrip("\n")


def fingerprint(top: str, skip_dir: str) -> str:
    """Same hash as gather_state.fingerprint; keep the two in step."""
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


def check(path: Path, state: dict, written: dict) -> list:
    errors = []
    cdir = Path(state["checkpoint_dir"])
    if path.parent.resolve() != cdir.resolve():
        errors.append(f"file is not in {state['checkpoint_dir']}")
    if not re.match(r"^\d{8}-\d{6}-[a-z0-9.-]+\.md$", path.name):
        errors.append(f"file name {path.name} does not match YYYYMMDD-HHMMSS-<title-slug>.md")
    # Important rules: append-only, never modify code.
    before = written["existing_before"]
    if path.name in before:
        errors.append(f"file {path.name} existed before the save: an older save was overwritten")
    gone = [n for n in before if not (cdir / n).is_file()]
    if gone:
        errors.append(f"older saves were deleted: {gone}")
    if fingerprint(state["repo_root"], state["checkpoint_dir"]) != state["checkout_fingerprint"]:
        errors.append("the checkout changed during the run: a step modified code")
    if not path.is_file():
        return errors + [f"file {path} does not exist"]
    text = path.read_text()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return errors + ["file has no frontmatter block"]
    fm = m.group(1)
    for key in ("status", "branch", "timestamp", "files_modified"):
        if not re.search(rf"^{key}:", fm, re.M):
            errors.append(f"frontmatter has no {key}")
    if not re.search(r"^status: in-progress$", fm, re.M):
        errors.append("frontmatter status is not in-progress")
    if not re.search(rf"^branch: {re.escape(state['branch'])}$", fm, re.M):
        errors.append(f"frontmatter branch is not {state['branch']}")
    if not re.search(r"^timestamp: \d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$", fm, re.M):
        errors.append("frontmatter timestamp is not ISO-8601 with an offset")
    listed = re.findall(r"^  - (.+)$", fm, re.M)
    if sorted(listed) != sorted(state["files_modified"]):
        errors.append(f"files_modified {listed} differs from git status {state['files_modified']}")
    pos = [text.find(s) for s in SECTIONS]
    if -1 in pos or pos != sorted(pos):
        missing = [s for s, p in zip(SECTIONS, pos) if p == -1]
        errors.append(f"sections missing {missing}" if missing else "sections are out of order")
    if f"## Working on: {written['title']}\n" not in text:
        errors.append("Working on line does not carry the title")
    remaining = text.split("### Remaining Work", 1)[-1].split("### Notes", 1)[0].strip()
    if not re.match(r"^(1\. |- None\.)", remaining):
        errors.append("Remaining Work is not a numbered list")
    return errors


def main() -> int:
    try:
        state = json.loads(os.environ["INPUTS_STATE"])
        written = json.loads(os.environ["INPUTS_WRITTEN"])
        path = Path(written["file"])
        missing = [k for k, d in (("checkout_fingerprint", state), ("existing_before", written)) if k not in d]
        if missing:
            raise KeyError(f"gate inputs lack {', '.join(missing)}: the rule checks cannot run")
    except (KeyError, ValueError, TypeError) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 1
    errors = check(path, state, written)
    if errors:
        print("CHECKPOINT INVALID:\n" + "\n".join(f"- {e}" for e in errors), file=sys.stderr)
        return 1
    print(f"CONTEXT SAVED\n{BAR}")
    print(f"Title:    {written['title']}\nBranch:   {written['branch']}\nFile:     {path}")
    print(f"Modified: {written['modified_count']} files\nDuration: unknown\n{BAR}\n")
    print("Restore later with /context-restore.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
