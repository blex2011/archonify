"""Gate: the checkpoint file matches the format context-restore reads, and no code changed.

Inputs (env): INPUTS_STATE (gather_state JSON), INPUTS_WRITTEN (write_checkpoint JSON).
Exit 0 and print a confirmation block, or exit 1 and name every failed check.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SECTIONS = ["## Working on:", "### Summary", "### Decisions Made", "### Remaining Work", "### Notes"]


def check(text: str, name: str, state: dict, status_now: str) -> list:
    errors = []
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return ["file has no frontmatter block"]
    fm = m.group(1)
    for key in ("status", "branch", "timestamp", "files_modified"):
        if not re.search(rf"^{key}:", fm, re.M):
            errors.append(f"frontmatter has no {key}")
    if not re.search(rf"^branch: {re.escape(state['branch'])}$", fm, re.M):
        errors.append(f"frontmatter branch is not {state['branch']}")
    listed = re.findall(r"^  - (.+)$", fm, re.M)
    if sorted(listed) != sorted(state["files_modified"]):
        errors.append(f"files_modified {listed} differs from git {state['files_modified']}")
    pos = [text.find(s) for s in SECTIONS]
    if -1 in pos or pos != sorted(pos):
        errors.append("sections are missing or out of order")
    if not re.match(r"^\d{8}-\d{6}-[a-z0-9.-]+\.md$", name):
        errors.append(f"file name {name} does not match YYYYMMDD-HHMMSS-<slug>.md")
    if status_now != state["status_short"]:
        errors.append("git status changed during the run: a step modified the checkout")
    return errors


def main() -> int:
    state = json.loads(os.environ["INPUTS_STATE"])
    written = json.loads(os.environ["INPUTS_WRITTEN"])
    path = Path(written["file"])
    status_now = subprocess.run(["git", "status", "--short"], capture_output=True, text=True).stdout.rstrip("\n")
    errors = check(path.read_text(), path.name, state, status_now)
    if errors:
        print("CHECKPOINT INVALID: " + "; ".join(errors), file=sys.stderr)
        return 1
    print("CONTEXT SAVED\n" + "=" * 40)
    print(f"Title:    {written['title']}\nBranch:   {written['branch']}\nFile:     {path}")
    print(f"Modified: {written['modified_count']} files\nDuration: unknown\n" + "=" * 40)
    print("Restore later with /context-restore.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
