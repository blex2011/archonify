"""Write one append-only checkpoint file from the git state and the caller's summary.

Inputs (env): INPUTS_STATE (gather_state JSON), INPUTS_SUMMARY (caller summary JSON text),
INPUTS_TITLE (optional title override). Output: one JSON object on stdout.
"""
import json
import os
import re
import secrets
import sys
from datetime import datetime
from pathlib import Path

REQUIRED = {"title": str, "summary": str, "decisions": list, "remaining": list, "notes": list}


def parse_summary(text: str) -> dict:
    data = json.loads(text)
    missing = [k for k, t in REQUIRED.items() if not isinstance(data.get(k), t)]
    if missing:
        raise ValueError(f"summary JSON is missing or has the wrong type for: {', '.join(missing)}")
    if not data["summary"].strip() or not data["remaining"]:
        raise ValueError("summary JSON needs a non-empty summary and at least one remaining step")
    return data


def title_slug(raw: str) -> str:
    s = re.sub(r"[ \t]+", "-", raw.lower())
    return re.sub(r"[^a-z0-9.-]", "", s)[:60] or "untitled"


def bullets(items: list, numbered: bool = False) -> str:
    if not items:
        return "- None."
    return "\n".join(f"{i}. {x}" if numbered else f"- {x}" for i, x in enumerate(items, 1))


def render(state: dict, s: dict, title: str, now: datetime) -> str:
    files = "\n".join(f"  - {f}" for f in state["files_modified"])
    fm_files = f"files_modified:\n{files}" if files else "files_modified: []"
    return (
        "---\n"
        "status: in-progress\n"
        f"branch: {state['branch']}\n"
        f"timestamp: {now.isoformat(timespec='seconds')}\n"
        f"{fm_files}\n"
        "---\n\n"
        f"## Working on: {title}\n\n"
        f"### Summary\n\n{s['summary'].strip()}\n\n"
        f"### Decisions Made\n\n{bullets(s['decisions'])}\n\n"
        f"### Remaining Work\n\n{bullets(s['remaining'], numbered=True)}\n\n"
        f"### Notes\n\n{bullets(s['notes'])}\n"
    )


def main() -> int:
    state = json.loads(os.environ["INPUTS_STATE"])
    try:
        s = parse_summary(os.environ["INPUTS_SUMMARY"])
    except (ValueError, json.JSONDecodeError) as e:
        print(f"bad summary input: {e}", file=sys.stderr)
        return 1
    title = (os.environ.get("INPUTS_TITLE") or "").strip() or s["title"].strip() or "untitled"
    now = datetime.now().astimezone()
    cdir = Path(state["checkpoint_dir"])
    cdir.mkdir(parents=True, exist_ok=True)
    path = cdir / f"{now:%Y%m%d-%H%M%S}-{title_slug(title)}.md"
    if path.exists():
        path = path.with_name(f"{path.stem}-{secrets.token_hex(2)}.md")
    with path.open("x") as f:  # "x": never overwrite an existing checkpoint
        f.write(render(state, s, title, now))
    print(json.dumps({"file": str(path), "title": title, "branch": state["branch"],
                      "modified_count": len(state["files_modified"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
