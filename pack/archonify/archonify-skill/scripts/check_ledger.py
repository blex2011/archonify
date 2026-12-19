"""Gate: the ledger is well formed, covers every section of SKILL.md, and decides fit.

Inputs (env): ARTIFACTS_DIR (ledger.json, source.md), INPUTS_MIN_STEPS.
Prints {ok, fit, steps, errors[], uncovered[], site_count, site_summary}. Exit 0; the loop reads `ok`.
"""
import json
import os
import re
import sys
from pathlib import Path

KINDS = {"code", "judge", "caller", "pause", "dropped"}
PLANS = {"keep", "input", "config", "drop"}
SEG = r"[\w.*<>-]"  # no "$": a path under a shell variable is not hard-coded
# Values that may tie a skill to one machine, person or organization. Absolute paths, home paths
# and addresses count in every file; relative paths and dot-names only outside test files.
ANY_FILE = [
    r"(?<![\w.])/(?:Users|Volumes|home|private|opt|mnt|srv)/[^\s`'\")\]]+",
    r"(?<![\w/])(?:~|\$HOME|\$\{HOME\})/[^\s`'\")\]]+",
    r"[\w.+-]+@[\w-]+\.[\w.]+",
]
NON_TEST = [
    rf"`((?:{SEG}+/)+{SEG}*)`",
    r"`(\.[A-Za-z][\w-]+/?)`",
    rf"[\"']((?:{SEG}+/)+{SEG}*)[\"']",
    r"[\"'](\.[A-Za-z][\w-]+/?)[\"']",
]
FIELDS = ["id", "title", "source_lines", "kind", "inputs", "outputs", "why", "next"]


def headings(source: str) -> list:
    """Line numbers of markdown headings in SKILL.md (the first FILE block), outside code fences."""
    block = source.split("===== FILE ", 2)[1]
    out, fenced = [], False
    for line in block.splitlines()[1:]:
        m = re.match(r"\s*(\d+)\| (.*)$", line)
        if not m:
            continue
        text = m.group(2)
        if text.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,4} \S", text):
            out.append((int(m.group(1)), text.strip()))
    return out


def site_candidates(source: str) -> dict:
    """Each value that looks tied to one setup, with the first place it occurs ("file:line")."""
    out = {}
    for block in source.split("===== FILE ")[1:]:
        name = block.split(" =====", 1)[0]
        test = Path(name).name.startswith("test_") or "tests/" in name
        for line in block.splitlines()[1:]:
            m = re.match(r"\s*(\d+)\| (.*)$", line)
            if not m:
                continue
            for pat in ANY_FILE + ([] if test else NON_TEST):
                for hit in re.finditer(pat, m.group(2)):
                    v = (hit.group(1) if hit.groups() else hit.group(0)).rstrip(".,:;")
                    if len(v.strip("./")) > 1:
                        out.setdefault(v, f"{name}:{m.group(1)}")
    return out


def check_site(ledger: dict, source: str) -> tuple:
    """Every candidate is covered by a site_values row whose value is real source text."""
    errors, rows = [], ledger.get("site_values")
    if not isinstance(rows, list):
        return ["ledger has no site_values list (an empty list is fine when the source has none)"], []
    plain = "\n".join(re.sub(r"^\s*\d+\| ", "", ln) for ln in source.splitlines())
    for r in rows:
        v = str(r.get("value", ""))
        if not v or v not in plain:
            errors.append(f"site value {v!r} is not text of the source; copy it exactly")
        if not isinstance(r.get("generic"), bool):
            errors.append(f"site value {v!r}: generic must be true or false")
        if r.get("plan") not in PLANS:
            errors.append(f"site value {v!r}: plan {r.get('plan')!r} is not one of {sorted(PLANS)}")
    values = [str(r.get("value", "")) for r in rows if r.get("value")]
    for v, where in site_candidates(source).items():
        if not any(x in v for x in values):
            errors.append(f"site value {v!r} ({where}) has no site_values row")
    return errors, [r for r in rows if r.get("generic") is False]


def check(ledger: dict, source: str, min_steps: int) -> dict:
    errors = []
    steps = ledger.get("steps")
    if not isinstance(steps, list) or not steps:
        return {"ok": False, "fit": False, "steps": 0, "errors": ["ledger has no steps list"], "uncovered": [],
                "site_count": 0, "site_summary": ""}
    ids = [s.get("id") for s in steps]
    if len(set(ids)) != len(ids):
        errors.append("step ids are not unique")
    for s in steps:
        miss = [f for f in FIELDS if f not in s]
        if miss:
            errors.append(f"{s.get('id', '?')}: missing {', '.join(miss)}")
        if s.get("kind") not in KINDS:
            errors.append(f"{s.get('id', '?')}: kind {s.get('kind')!r} is not one of {sorted(KINDS)}")
        if s.get("kind") == "dropped" and not s.get("drop_reason"):
            errors.append(f"{s.get('id', '?')}: dropped with no drop_reason")
        for n in s.get("next", []):
            if n not in ids:
                errors.append(f"{s.get('id', '?')}: next names unknown step {n}")
        sl = s.get("source_lines")
        if not (isinstance(sl, list) and len(sl) == 2 and all(isinstance(x, int) for x in sl) and sl[0] <= sl[1]):
            errors.append(f"{s.get('id', '?')}: source_lines must be [start, end]")
    ranges = [s["source_lines"] for s in steps if isinstance(s.get("source_lines"), list) and len(s["source_lines"]) == 2]
    uncovered = [f"line {n}: {h}" for n, h in headings(source) if not any(a <= n <= b for a, b in ranges)]
    live = [s for s in steps if s.get("kind") != "dropped"]
    produced = {o for s in live for o in s.get("outputs", [])}
    handoff = any(i in produced for s in live for i in s.get("inputs", []))
    fit = len(live) >= min_steps and handoff
    site_errors, site = check_site(ledger, source)
    errors += site_errors
    summary = "\n".join(f"- {r['value']}: {r.get('what', '')} Proposal: {r['plan']}. {r.get('proposal', '')}" for r in site)
    return {"ok": not errors and not uncovered, "fit": fit, "steps": len(live),
            "errors": errors, "uncovered": uncovered, "site_count": len(site), "site_summary": summary}


def main() -> int:
    art = Path(os.environ["ARTIFACTS_DIR"])
    try:
        ledger = json.loads((art / "ledger.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(json.dumps({"ok": False, "fit": False, "steps": 0, "errors": [f"ledger.json unreadable: {e}"], "uncovered": [],
                          "site_count": 0, "site_summary": ""}))
        return 0
    result = check(ledger, (art / "source.md").read_text(), int(os.environ.get("INPUTS_MIN_STEPS") or 3))
    (art / "ledger-check.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
