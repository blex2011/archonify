"""List saved checkpoints, newest first, for the current branch or all branches.

Inputs (env): INPUTS_STATE (gather_state JSON), INPUTS_ALL ("true" for every branch).
"""
import json
import os
import re
import sys
from pathlib import Path


def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return dict(re.findall(r"^(status|branch|timestamp): (.*)$", m.group(1), re.M)) if m else {}


def main() -> int:
    state = json.loads(os.environ["INPUTS_STATE"])
    show_all = os.environ.get("INPUTS_ALL", "").lower() == "true"
    cdir = Path(state["checkpoint_dir"])
    files = sorted(cdir.glob("*.md"), reverse=True) if cdir.is_dir() else []
    rows = []
    for f in files:
        fm = frontmatter(f.read_text())
        if show_all or fm.get("branch") == state["branch"]:
            m = re.match(r"^(\d{4})(\d{2})(\d{2})-\d{6}-(.*)\.md$", f.name)
            date, title = (f"{m[1]}-{m[2]}-{m[3]}", m[4]) if m else ("?", f.stem)
            rows.append((date, title, fm.get("branch", "?"), fm.get("status", "?")))
    if not rows:
        print("No saved contexts yet. Run /context-save to save your current working state.")
        return 0
    scope = "all branches" if show_all else f"{state['branch']} branch"
    print(f"SAVED CONTEXTS ({scope})\n" + "=" * 40)
    for i, (date, title, branch, status) in enumerate(rows, 1):
        mid = f"{branch:<20}" if show_all else ""
        print(f"{i:<3}{date}  {title:<25}{mid}{status}")
    print("=" * 40)
    return 0


if __name__ == "__main__":
    sys.exit(main())
