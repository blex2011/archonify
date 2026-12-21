"""Run one A/B arm: a skill on a harness against a fixture case, and record tokens and output.

Usage: python3 run_arm.py --skill context-save --harness claude|codex --case small --rep 1 --out DIR

The arm writes DIR/result.json and copies every saved checkpoint file into DIR/saved/.
GSTACK_STATE_ROOT points at a per-run temp folder, so runs never write into ~/.gstack.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from make_fixture import CASES, build  # noqa: E402

ARCHON_HOME = Path(os.environ.get("ARCHON_HOME", Path.home() / ".archon"))
TIMEOUT_S = 900


SKILLS = json.loads((Path(__file__).parent / "skills.json").read_text())


def family(skill: str) -> str:
    return skill.removesuffix("-archon")


def prompt_for(skill: str, case: dict) -> str:
    title = f' Use the title "{case["title"]}".' if case["title"] else ""
    ask = SKILLS[family(skill)]["ask"].format(skill=skill)
    return (
        "Here is the work session so far:\n\n"
        f"{case['transcript']}\n\n"
        f"{ask}{title} Do not change any code."
    )


def claude_tokens(stdout: str) -> dict:
    r = json.loads(stdout)
    u = r.get("usage", {})
    return {
        "input": u.get("input_tokens", 0),
        "output": u.get("output_tokens", 0),
        "cacheRead": u.get("cache_read_input_tokens", 0),
        "cacheWrite": u.get("cache_creation_input_tokens", 0),
        "final_text": r.get("result", ""),
        "is_error": r.get("is_error", False),
    }


def codex_tokens(stdout: str) -> dict:
    t = {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "final_text": "", "is_error": False}
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "turn.completed":
            u = ev.get("usage", {})
            t["input"] += u.get("input_tokens", 0)
            t["cacheRead"] += u.get("cached_input_tokens", 0)
            t["output"] += u.get("output_tokens", 0)
        elif ev.get("type") == "item.completed" and ev.get("item", {}).get("type") == "agent_message":
            t["final_text"] = ev["item"].get("text", "")
        elif ev.get("type") in ("turn.failed", "error"):
            t["is_error"] = True
    return t


def archon_tokens(repo: Path, since: float) -> dict:
    """Sum workflow_complete tokens of every Archon run started on this repo after `since`."""
    total = {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "runs": 0}
    logs = ARCHON_HOME / "workspaces" / "_local" / repo.name / "logs"
    for log in logs.glob("*.jsonl") if logs.is_dir() else []:
        if log.stat().st_mtime < since:
            continue
        for line in log.open():
            ev = json.loads(line)
            if ev.get("type") == "workflow_complete":
                total["runs"] += 1
                for k in ("input", "output", "cacheRead", "cacheWrite"):
                    total[k] += ev.get("tokens", {}).get(k, 0)
    return total


def forget_archon_project(repo: Path) -> None:
    """Remove the Archon project the wrapper registered for this temp repo, and its workspace folder."""
    for _ in range(3):  # list, remove, then list again until the project is gone
        try:
            listed = subprocess.run(["archon", "project", "list", "--json"], capture_output=True, text=True, timeout=60)
            data = json.loads(listed.stdout)
            projects = data.get("projects", data) if isinstance(data, dict) else data
            mine = [p for p in projects if Path(p["path"]).resolve() == repo.resolve()]
            for proj in mine:
                subprocess.run(["archon", "project", "remove", "--project", proj["id"], "--json"],
                               capture_output=True, timeout=60)
            if not mine:
                break
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            pass
        except OSError:  # no archon on this machine, so no project either
            break
    else:
        print(f"cleanup: Archon project for {repo} may still be registered", file=sys.stderr)
    ws = ARCHON_HOME / "workspaces" / "_local" / repo.name
    if ws.is_dir():
        subprocess.run(["chmod", "-R", "u+w", str(ws)], capture_output=True)  # frozen workflow sources are read-only
        shutil.rmtree(ws, ignore_errors=True)


def skill_source(skill: str) -> Path:
    """The real folder of a skill. ARCHONIFY_SKILL_DIRS (os.pathsep list) adds folders to search first."""
    extra = [Path(d).expanduser() for d in os.environ.get("ARCHONIFY_SKILL_DIRS", "").split(os.pathsep) if d]
    for base in (*extra, Path.home() / ".agents" / "skills", Path.home() / ".claude" / "skills"):
        if (base / skill / "SKILL.md").exists():
            return (base / skill).resolve()
    raise SystemExit(f"skill not found: {skill}")


def isolated_home(skill: str, home: Path) -> Path:
    """A HOME where Codex sees only this arm's skill.

    The -archon wrapper copies the source skill's trigger words, so with both visible Codex
    picks either one. Every other home entry is a link to the real one (auth, config, caches)."""
    real = Path.home()
    home.mkdir()
    for e in real.iterdir():
        if e.name not in (".agents", ".codex"):
            (home / e.name).symlink_to(e)
    (home / ".agents" / "skills").mkdir(parents=True)
    (home / ".agents" / "skills" / skill).symlink_to(skill_source(skill))
    (home / ".codex").mkdir()
    for e in (real / ".codex").iterdir():
        if e.name != "skills":
            (home / ".codex" / e.name).symlink_to(e)
    (home / ".codex" / "skills").mkdir()
    if (real / ".codex" / "skills" / ".system").exists():
        (home / ".codex" / "skills" / ".system").symlink_to(real / ".codex" / "skills" / ".system")
    return home


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", required=True)
    ap.add_argument("--harness", choices=["claude", "codex"], required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    case = json.loads(CASES.read_text())[a.case]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    repo = build(a.case)
    state = Path(str(repo) + "-state")
    state.mkdir()
    home = Path(str(repo) + "-home")
    try:
        return run(a, case, out, repo, state, home)
    finally:  # temp repos, state, the isolated home and the Archon project go away on pass, fail and crash
        forget_archon_project(repo)
        shutil.rmtree(home, ignore_errors=True)  # removes the links, never their targets
        shutil.rmtree(repo, ignore_errors=True)
        shutil.rmtree(state, ignore_errors=True)
        shutil.rmtree(Path.home() / ".gstack" / "projects" / repo.name, ignore_errors=True)


def run(a, case: dict, out: Path, repo: Path, state: Path, home: Path) -> int:
    env = {**os.environ, "GSTACK_STATE_ROOT": str(state)}
    if a.harness == "codex":
        env["HOME"] = str(isolated_home(a.skill, home))
    prompt = prompt_for(a.skill, case)
    status_before = subprocess.run(["git", "-C", str(repo), "status", "--short"], capture_output=True, text=True).stdout
    if a.harness == "claude":
        cmd = ["claude", "-p", prompt, "--output-format", "json", "--permission-mode", "bypassPermissions"]
    else:
        cmd = ["codex", "exec", "--json", "--dangerously-bypass-approvals-and-sandbox", "-C", str(repo), prompt]

    start = time.time()
    try:
        p = subprocess.run(cmd, cwd=repo, env=env, capture_output=True, text=True, timeout=TIMEOUT_S,
                           stdin=subprocess.DEVNULL)  # codex exec waits for stdin when it is open
        stdout, stderr, code = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        stdout, stderr, code = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "TIMEOUT", -1
    elapsed = time.time() - start

    (out / "stdout.txt").write_text(stdout)
    (out / "stderr.txt").write_text(stderr)
    try:
        tokens = claude_tokens(stdout) if a.harness == "claude" else codex_tokens(stdout)
    except (json.JSONDecodeError, KeyError):
        tokens = {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "final_text": "", "is_error": True}
    tokens["archon"] = archon_tokens(repo, start)

    saved = sorted(state.rglob("*.md"))
    # the original skill can ignore GSTACK_STATE_ROOT and write to ~/.gstack: collect and remove those files too
    home_dir = Path.home() / ".gstack" / "projects" / repo.name
    home_saved = sorted(home_dir.rglob("*.md")) if home_dir.is_dir() else []
    stray = sorted(p for p in repo.rglob("*.md") if p.stat().st_mtime >= start and ".git" not in p.parts
                   and not p.relative_to(repo).as_posix() in status_before)
    (out / "saved").mkdir(exist_ok=True)
    for f in saved + home_saved + stray:
        shutil.copy2(f, out / "saved" / f.name)

    git_status = subprocess.run(["git", "-C", str(repo), "status", "--short"], capture_output=True, text=True).stdout
    result = {
        "skill": a.skill, "harness": a.harness, "case": a.case, "rep": a.rep,
        "exit_code": code, "elapsed_s": round(elapsed, 1), "tokens": tokens,
        "saved_files": [str(f.relative_to(state)) for f in saved],
        "home_files": [str(f.relative_to(home_dir.parent.parent)) for f in home_saved],
        "stray_files": [str(f.relative_to(repo)) for f in stray],
        "repo": str(repo), "state_root": str(state), "git_status_before": status_before, "git_status_after": git_status,
    }
    (out / "result.json").write_text(json.dumps(result, indent=2))
    shutil.rmtree(repo, ignore_errors=True)
    shutil.rmtree(state, ignore_errors=True)
    shutil.rmtree(home_dir, ignore_errors=True)
    print(json.dumps({k: result[k] for k in ("harness", "case", "rep", "exit_code", "elapsed_s", "saved_files")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
