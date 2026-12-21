"""Compute the checkpoint path and write one append-only checkpoint file.

Ledger rows: compute-path, write-file. One script, so the free-name check and the
exclusive create happen in one process and a same-second save never overwrites.

Inputs (env): INPUTS_STATE (gather_state JSON), INPUTS_SUMMARY (caller summary JSON text),
INPUTS_TITLE (optional title the user typed). Output: one JSON object on stdout.
"""
import json
import os
import re
import secrets
import string
import sys
from datetime import datetime
from pathlib import Path

FIELDS = {"title": str, "summary": str, "decisions": list, "remaining": list, "notes": list}


def parse_summary(text: str) -> dict:
    if not text.strip():
        raise ValueError("summary input is empty: pass the caller's JSON with --input-file summary=<path>")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("summary JSON must be an object")
    bad = [k for k, t in FIELDS.items() if not isinstance(data.get(k), t)]
    bad += [k for k in ("decisions", "remaining", "notes")
            if isinstance(data.get(k), list) and not all(isinstance(x, str) for x in data[k])]
    if bad:
        raise ValueError(f"summary JSON is missing or has the wrong type for: {', '.join(sorted(set(bad)))}")
    if not data["summary"].strip():
        raise ValueError("summary JSON has an empty summary")
    return data


def title_slug(raw: str) -> str:
    """Same allowlist as the source: lowercase, blanks to '-', keep a-z 0-9 - ., cap 60."""
    s = re.sub(r"-+", "-", re.sub(r"[ \t]", "-", raw.lower()))  # tr -s ' \t' '-' squeezes every '-' run
    return re.sub(r"[^a-z0-9.-]", "", s)[:60] or "untitled"


def one_line(x: str) -> str:
    return " ".join(x.split())


def bullets(items: list, numbered: bool = False) -> str:
    if not items:
        return "- None."
    return "\n".join(f"{i}. {one_line(x)}" if numbered else f"- {one_line(x)}" for i, x in enumerate(items, 1))


def render(state: dict, s: dict, title: str, stamp: str) -> str:
    files = "\n".join(f"  - {f}" for f in state["files_modified"])
    fm_files = f"files_modified:\n{files}" if files else "files_modified: []"
    return (
        "---\n"
        "status: in-progress\n"
        f"branch: {state['branch']}\n"
        f"timestamp: {stamp}\n"
        f"{fm_files}\n"
        "---\n\n"
        f"## Working on: {title}\n\n"
        f"### Summary\n\n{s['summary'].strip()}\n\n"
        f"### Decisions Made\n\n{bullets(s['decisions'])}\n\n"
        f"### Remaining Work\n\n{bullets(s['remaining'], numbered=True)}\n\n"
        f"### Notes\n\n{bullets(s['notes'])}\n"
    )


def main() -> int:
    try:
        state = json.loads(os.environ["INPUTS_STATE"])
        s = parse_summary(os.environ.get("INPUTS_SUMMARY", ""))
    except (KeyError, ValueError) as e:  # JSONDecodeError is a ValueError
        print(f"bad input: {e}", file=sys.stderr)
        return 1
    title = one_line(os.environ.get("INPUTS_TITLE") or "") or one_line(s["title"]) or "untitled"
    now = datetime.now().astimezone()
    stamp = now.isoformat(timespec="seconds")
    cdir = Path(state["checkpoint_dir"])
    cdir.mkdir(parents=True, exist_ok=True)
    existing_before = sorted(f.name for f in cdir.iterdir() if f.is_file())
    base = f"{now:%Y%m%d-%H%M%S}-{title_slug(title)}"
    path = cdir / f"{base}.md"
    for _ in range(10):
        try:
            with path.open("x") as f:  # "x": append-only, never overwrite an existing checkpoint
                f.write(render(state, s, title, stamp))
            break
        except FileExistsError:
            suffix = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(4))
            path = cdir / f"{base}-{suffix}.md"
    else:
        print(f"could not find a free file name for {base}", file=sys.stderr)
        return 1
    print(json.dumps({"file": str(path), "title": title, "branch": state["branch"], "timestamp": stamp,
                      "modified_count": len(state["files_modified"]),
                      "existing_before": existing_before}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
