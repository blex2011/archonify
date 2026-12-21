"""List saved checkpoints, newest first by file name, for the current branch or all branches.

Inputs (env): INPUTS_STATE (gather_state JSON), INPUTS_ALL ("true" for every branch).
Ledger rows: list-gather, list-display.
Prints the SAVED CONTEXTS table, or the no-saved-contexts message.
"""
import json
import os
import re
import sys
from pathlib import Path

BAR = "═" * 40


def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return dict(re.findall(r"^(status|branch|timestamp): (.*)$", m.group(1), re.M)) if m else {}


def main() -> int:
    try:
        state = json.loads(os.environ["INPUTS_STATE"])
    except (KeyError, ValueError) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 1
    show_all = os.environ.get("INPUTS_ALL", "").strip().lower() in ("true", "1", "yes")
    cdir = Path(state["checkpoint_dir"])
    files = sorted((f for f in cdir.glob("*.md") if f.is_file()), key=lambda f: f.name, reverse=True) if cdir.is_dir() else []
    rows = []
    for f in files:
        try:
            fm = frontmatter(f.read_text())
        except (OSError, UnicodeDecodeError) as e:
            print(f"skipped {f.name}: {e}", file=sys.stderr)
            continue
        if show_all or fm.get("branch") == state["branch"]:
            m = re.match(r"^(\d{4})(\d{2})(\d{2})-\d{6}-(.*)\.md$", f.name)
            date, title = (f"{m[1]}-{m[2]}-{m[3]}", m[4]) if m else ("?", f.stem)
            rows.append((date, title, fm.get("branch", "?"), fm.get("status", "?")))
    if not rows:
        print("No saved contexts yet. Run /context-save to save your current working state.")
        return 0
    scope = "all branches" if show_all else f"{state['branch']} branch"
    head = f"{'#':<3}{'Date':<12}{'Title':<25}" + (f"{'Branch':<20}" if show_all else "") + "Status"
    rule = "─  " + "─" * 10 + "  " + "─" * 23 + "  " + ("─" * 18 + "  " if show_all else "") + "─" * 11
    print(f"SAVED CONTEXTS ({scope})\n{BAR}\n{head}\n{rule}")
    for i, (date, title, branch, status) in enumerate(rows, 1):
        mid = f"{branch:<18}  " if show_all else ""
        print(f"{i:<3}{date:<12}{title:<23}  {mid}{status}")
    print(BAR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
