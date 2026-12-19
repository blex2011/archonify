"""Gate: turn the answer to the hard-coded values review into go or stop, and save the person's comment.

Inputs (env): INPUTS_DECISION ("approve", "reject", or "none" when no review ran), INPUTS_TEXT, ARTIFACTS_DIR.
Writes $ARTIFACTS_DIR/site-instructions.txt (empty when there is no comment). Prints {go, instructions}.
"""
import json
import os
import sys
from pathlib import Path


def main() -> int:
    decision = os.environ.get("INPUTS_DECISION", "")
    text = os.environ.get("INPUTS_TEXT", "").strip()
    if decision not in ("approve", "reject", "none"):
        print(f"unknown review decision {decision!r}", file=sys.stderr)
        return 1
    (Path(os.environ["ARTIFACTS_DIR"]) / "site-instructions.txt").write_text(text + "\n" if text else "")
    print(json.dumps({"go": decision != "reject", "instructions": text}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
