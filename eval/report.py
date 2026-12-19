"""Write RESULTS.md from one or more score.json files.

Usage: python3 report.py results/A/score.json results/B/score.json > ../RESULTS.md
"""
import json
import statistics as st
import sys
from collections import defaultdict


def fmt(x: float) -> str:
    return f"{x:,.0f}"


def main() -> int:
    # archon-v1 is the first converter output, kept to show its bug; other set-aside folders stay out
    rows = [r for f in sys.argv[1:] for r in json.load(open(f)) if r["arm"] in ("original", "archon", "archon-v1")]
    groups = defaultdict(list)
    for r in rows:
        groups[(r["skill"].removesuffix("-archon"), r["harness"], r["arm"])].append(r)
    print("# Results\n")
    print("Each row is one source skill on one harness. `original` runs the source skill. `archon` runs the")
    print("`-archon` wrapper skill made by archonify. Every run gets the same fixed transcript and test repo")
    print("(3 cases: small, medium, messy; 5 runs each). Tokens count the agent session plus the Archon run.")
    print("Checks are deterministic (one output file, right place, right format, no code change). The judge is")
    print("GLM 5.4 through Ollama; it sees the transcript, the repo and the saved file, never the arm.\n")
    print("| Skill | Harness | Arm | Runs | Checks pass | Median tokens | Median output tokens | Median seconds | Completeness | Accuracy | Usefulness | Judged |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (skill, harness, arm), v in sorted(groups.items()):
        # a session with 0 tokens lost its usage record; it stays out of the token median
        tot = [r["tokens_session"] + r["tokens_archon"] for r in v if r["tokens_session"]] or [0]
        j = [r["judge"] for r in v if "judge" in r and "error" not in r["judge"]]
        mean = lambda k: f"{st.mean(x[k] for x in j):.1f}" if j else "n/a"
        print(f"| {skill} | {harness} | {arm} | {len(v)} | {sum(r['pass'] for r in v)}/{len(v)} | {fmt(st.median(tot))} "
              f"| {fmt(st.median(r['output_tokens'] for r in v))} | {st.median(r['elapsed_s'] for r in v):.0f} "
              f"| {mean('completeness')} | {mean('accuracy')} | {mean('usefulness')} | {len(j)}/{len(v)} |")
    print("\n## Failed checks\n")
    fails = defaultdict(int)
    for r in rows:
        for c, ok in r["checks"].items():
            if not ok:
                fails[(r["skill"].removesuffix("-archon"), r["harness"], r["arm"], c)] += 1
    if not fails:
        print("None.")
    for (skill, harness, arm, c), n in sorted(fails.items()):
        print(f"- {skill}, {harness}, {arm}: `{c}` failed {n} time(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
