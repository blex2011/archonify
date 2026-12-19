"""Gate: the checkpoint file matches the format context-restore reads.

Inputs (env): INPUTS_STATE (gather_state JSON), INPUTS_WRITTEN (write_checkpoint JSON).
Exit 0 and print the CONTEXT SAVED block, or exit 1 and name every failed check on stderr.
"""
import json
import os
import re
import sys
from pathlib import Path

SECTIONS = ["## Working on:", "### Summary", "### Decisions Made", "### Remaining Work", "### Notes"]
BAR = "═" * 40


def check(path: Path, state: dict, written: dict) -> list:
    errors = []
    if path.parent.resolve() != Path(state["checkpoint_dir"]).resolve():
        errors.append(f"file is not in {state['checkpoint_dir']}")
    if not re.match(r"^\d{8}-\d{6}-[a-z0-9.-]+\.md$", path.name):
        errors.append(f"file name {path.name} does not match YYYYMMDD-HHMMSS-<title-slug>.md")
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
    except (KeyError, ValueError) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 1
    path = Path(written["file"])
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
