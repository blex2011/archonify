"""Run every case x rep for one skill on one harness, one run at a time.

Usage: python3 run_batch.py --skill context-save --harness claude --reps 3 --out results/<date>/original
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", required=True)
    ap.add_argument("--harness", required=True)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cases = json.loads((HERE / "fixtures" / "context-save" / "cases.json").read_text())
    for case in cases:
        for rep in range(1, a.reps + 1):
            out = Path(a.out) / f"{a.harness}-{case}-{rep}"
            if (out / "result.json").exists():
                continue  # resume after a crash without redoing finished runs
            subprocess.run([sys.executable, str(HERE / "run_arm.py"), "--skill", a.skill, "--harness", a.harness,
                            "--case", case, "--rep", str(rep), "--out", str(out)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
