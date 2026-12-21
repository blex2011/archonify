"""Score A/B runs: deterministic checks per saved file, plus tokens. Optionally a blind judge.

Usage: python3 score.py results/<date> [--judge] > report.json
A run passes the deterministic checks when it saved exactly one file, under the repo's
own slug, with the frontmatter and sections context-restore reads, and changed no code.
"""
import argparse
import json
import re
import os
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
import sys
from pathlib import Path

HERE = Path(__file__).parent
CASES = json.loads((HERE / "fixtures" / "context-save" / "cases.json").read_text())
SECTIONS = ["## Working on:", "### Summary", "### Decisions Made", "### Remaining Work", "### Notes"]
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "glm-5.4:cloud")
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
RUBRIC = (HERE / "judge-rubric.md").read_text() if (HERE / "judge-rubric.md").exists() else ""
JUDGE_SCHEMA = json.dumps({
    "type": "object",
    "properties": {
        "completeness": {"type": "integer", "minimum": 1, "maximum": 10},
        "accuracy": {"type": "integer", "minimum": 1, "maximum": 10},
        "usefulness": {"type": "integer", "minimum": 1, "maximum": 10},
        "missing": {"type": "array", "items": {"type": "string"}},
        "invented": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["completeness", "accuracy", "usefulness", "missing", "invented"],
})


SKILLS = json.loads((HERE / "skills.json").read_text())


def expected_files(case: dict) -> set:
    return set(case.get("staged", {})) | set(case.get("dirty", {})) | set(case.get("untracked", {}))


def checks(r: dict, case: dict, run_dir: Path) -> dict:
    spec = SKILLS[r["skill"].removesuffix("-archon")]
    paths = r["saved_files"] + r.get("home_files", []) + r.get("stray_files", [])
    outs = [p for p in paths if re.match(spec["name_re"], Path(p).name)]
    # the skill's own output file (and an archived older handoff) is allowed to appear; nothing else may change
    after = [ln for ln in r["git_status_after"].splitlines()
             if not re.match(spec["name_re"], Path(ln[3:].rstrip("/")).name) and "archive/" not in ln]
    out = {"one_file": len(outs) == 1, "right_place": False, "format": False,
           "no_code_change": r["git_status_before"].splitlines() == after}
    if not r["skill"].endswith("-archon"):  # an original arm that ran the -archon workflow tests the wrong skill
        text = (run_dir / "stdout.txt").read_text()
        out["arm_isolated"] = "-archon --cwd" not in text and not re.search(r"--workflow \S+-archon", text)
    if spec["lists_files"]:
        out["files_listed"] = False
    if len(outs) != 1:
        return out
    p = outs[0]
    if spec["where"] == "state":
        out["right_place"] = p.split("/")[1] == Path(r["repo"]).name
    else:
        # "beside the work": the repo root, or a folder that held a changed file before the run
        entries = [ln[3:] for ln in r["git_status_before"].splitlines()]
        work = {str(Path(e).parent) for e in entries} | {e.rstrip("/") for e in entries if e.endswith("/")} | {"."}
        out["right_place"] = p in r.get("stray_files", []) and str(Path(p).parent) in work
    text = (run_dir / "saved" / Path(p).name).read_text()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    pos = [text.find(sec) for sec in spec["sections"]]
    fm_ok = all(m and re.search(rf"^{k}:", m.group(1), re.M) for k in spec["frontmatter"])
    out["format"] = bool(fm_ok) and -1 not in pos and pos == sorted(pos)
    if spec["lists_files"]:
        listed = set(re.findall(r"^  - (.+)$", m.group(1), re.M)) if m else set()
        out["files_listed"] = expected_files(case) <= listed
    out["_file"] = Path(p).name
    return out


def judge(case: dict, text: str, repo_state: str) -> dict:
    """Blind score through Ollama; the judge never sees which arm made the note."""
    prompt = (f"{RUBRIC}\n\n<transcript>\n{case['transcript']}\n</transcript>\n\n"
              f"<repo_state>\n{repo_state}\n</repo_state>\n\n"
              f"<saved_file>\n{text}\n</saved_file>\n")
    body = json.dumps({"model": JUDGE_MODEL, "stream": False, "format": json.loads(JUDGE_SCHEMA),
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    try:
        req = urllib.request.Request(f"{OLLAMA}/api/chat", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read())
        out = json.loads(data["message"]["content"])
        out["judge_model"] = JUDGE_MODEL
        out["judge_tokens"] = data.get("prompt_eval_count", 0) + data.get("eval_count", 0)
        return out
    except (OSError, json.JSONDecodeError, KeyError) as e:
        return {"error": str(e)[-300:]}


def repo_state(case: dict, r: dict) -> str:
    """Branch, commits, status and the current text of every file, as the run saw them."""
    files = {}
    for c in case["commits"]:
        files.update(c["files"])
    for k in ("staged", "dirty", "untracked"):
        files.update(case.get(k, {}))
    commits = "\n".join(c["msg"] for c in case["commits"])
    body = "\n".join(f"--- {name}\n{text}" for name, text in sorted(files.items()))
    return f"branch: main\ncommits (oldest first):\n{commits}\ngit status --short:\n{r['git_status_before']}\nfiles:\n{body}"


def judge_retry(case: dict, text: str, state: str) -> dict:
    out = judge(case, text, state)
    return judge(case, text, state) if "error" in out else out


def session_tokens(t: dict, harness: str) -> int:
    """Total session tokens. Codex already counts cached tokens in `input`; Claude Code reports them apart."""
    cached = 0 if harness == "codex" else t["cacheRead"] + t["cacheWrite"]
    return t["input"] + t["output"] + cached


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--judge", action="store_true")
    a = ap.parse_args()
    rows, todo = [], []
    for rj in sorted(a.root.rglob("result.json")):
        r = json.loads(rj.read_text())
        case = CASES[r["case"]]
        t = r["tokens"]
        ar = t.get("archon", {})
        row = {"arm": rj.parent.parent.name, "harness": r["harness"], "case": r["case"], "rep": r["rep"],
               "elapsed_s": r["elapsed_s"],
               "tokens_session": session_tokens(t, r["harness"]),
               # Archon also counts cached tokens in `input`
               "tokens_archon": ar.get("input", 0) + ar.get("output", 0),
               "output_tokens": t["output"] + ar.get("output", 0),
               "checks": checks(r, case, rj.parent)}
        main_file = row["checks"].pop("_file", None)
        row["skill"] = r["skill"]
        row["pass"] = all(row["checks"].values())
        saved = [rj.parent / "saved" / main_file] if main_file else []
        if a.judge and saved:
            jf = rj.parent / "judge.json"
            if not jf.exists() or "error" in json.loads(jf.read_text()):
                todo.append((jf, case, saved[0].read_text(), repo_state(case, r)))
            row["judge_file"] = str(jf)
        rows.append(row)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda t: t[0].write_text(json.dumps(judge_retry(*t[1:]), indent=2)), todo))
    for row in rows:
        if row.get("judge_file"):
            row["judge"] = json.loads(Path(row.pop("judge_file")).read_text())
    json.dump(rows, sys.stdout, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
