"""Gate: the generated workflow and wrapper skill are complete, valid and cover the ledger.

Inputs (env): INPUTS_LOADED (load_skill JSON), ARTIFACTS_DIR (ledger.json).
Prints {ok, errors[]} and writes $ARTIFACTS_DIR/verify.json. Exit 0; the loop reads `ok`.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

WRAPPER_MAX_LINES = 80
CLAUDE_ONLY = ["$ARGUMENTS", "${CLAUDE_SKILL_DIR}", "AskUserQuestion"]
PLANS = {"keep", "input", "config", "drop"}


def site_checks(out: Path, wf: dict, ledger: dict, skill: str) -> list:
    """Each private value has a final plan; a value planned away appears in no node, script or wrapper.
    A `config` value may stay as the default of a workflow input."""
    f = out / "site-values.json"
    if not f.is_file():
        return ["missing site-values.json"]
    plans = {r.get("value"): r.get("plan") for r in json.loads(f.read_text())}
    errors = []
    texts = {"workflow nodes": yaml.safe_dump(wf.get("nodes")), "wrapper skill": skill}
    texts |= {f"script {s.name}": s.read_text() for s in (out / "workflow" / "scripts").glob("*.py")}
    inputs = yaml.safe_dump(wf.get("inputs") or {})
    for row in ledger.get("site_values", []):
        if row.get("generic") is not False:
            continue
        v, plan = row["value"], plans.get(row["value"])
        if plan not in PLANS:
            errors.append(f"site-values.json has no valid plan for {v!r}")
            continue
        if plan == "keep":
            continue
        where = [k for k, t in texts.items() if v in t] + (["workflow inputs"] if plan != "config" and v in inputs else [])
        if where:
            errors.append(f"{v!r} has plan {plan} but still appears in: {', '.join(where)}")
    return errors


def node_ids(nodes: list) -> set:
    ids = set()
    for n in nodes or []:
        ids.add(n.get("id"))
        ids |= node_ids((n.get("loop_group") or {}).get("nodes", []))
    return ids


def static_checks(out: Path, new_name: str, ledger: dict) -> list:
    errors = []
    wf_file = out / "workflow" / f"{new_name}.yaml"
    skill_file = out / "skill" / new_name / "SKILL.md"
    for f in (wf_file, skill_file, out / "ledger-map.json", out / "REPORT.md"):
        if not f.is_file():
            errors.append(f"missing {f.relative_to(out)}")
    if errors:
        return errors
    wf = yaml.safe_load(wf_file.read_text())
    if wf.get("name") != new_name:
        errors.append(f"workflow name is {wf.get('name')!r}, expected {new_name!r}")
    ids = node_ids(wf.get("nodes"))
    for s in (out / "workflow" / "scripts").glob("*.py"):
        try:
            compile(s.read_text(), s.name, "exec")
        except SyntaxError as e:
            errors.append(f"script {s.name} does not compile: line {e.lineno}: {e.msg}")
    if not list((out / "workflow" / "fixtures").glob("*.stubs.yaml")):
        errors.append("workflow has no fixtures/*.stubs.yaml")

    skill = skill_file.read_text()
    m = re.search(r"^name:\s*(\S+)", skill, re.M)
    if not m or m.group(1) != new_name:
        errors.append(f"wrapper skill frontmatter name is not {new_name}")
    if len(skill.splitlines()) > WRAPPER_MAX_LINES:
        errors.append(f"wrapper skill has {len(skill.splitlines())} lines; limit is {WRAPPER_MAX_LINES}")
    if new_name not in skill.split("---", 2)[-1]:
        errors.append("wrapper skill body never names its workflow")
    errors += [f"wrapper skill uses Claude-only {t}" for t in CLAUDE_ONLY if t in skill]
    if f"--workflow {new_name}" not in skill or "--project" not in skill:
        errors.append(f"wrapper skill must run `archon workflow run --workflow {new_name} --project <id>` (Archon 0.20)")
    if re.search(r"workflow run (?!--)\S|--cwd\b", skill):
        errors.append("wrapper skill uses the removed run form (`workflow run <name>` or `--cwd`)")
    if "--input-file" in skill and not ("<<'" in skill and "rm -f" in skill and "poll" in skill):
        errors.append("wrapper skill must write the input file, run the workflow and delete the file in one command (top-level heredoc, rm -f), and tell the caller not to poll")
    for word in re.findall(r"<<'(\w+)'", skill):
        if not re.search(rf"^{word}$", skill, re.M):
            errors.append(f"wrapper skill heredoc end word {word} must be at column 0, or the shell never ends the heredoc")

    mapping = json.loads((out / "ledger-map.json").read_text())
    for step in ledger["steps"]:
        if step["kind"] == "dropped":
            continue
        target = mapping.get(step["id"])
        if target is None:
            errors.append(f"ledger step {step['id']} has no entry in ledger-map.json")
        elif step["kind"] == "caller" and target != "wrapper":
            errors.append(f"caller step {step['id']} must map to \"wrapper\", not {target}")
        elif target != "wrapper" and target not in ids:
            errors.append(f"ledger step {step['id']} maps to node {target}, which the workflow does not have")
    errors += site_checks(out, wf, ledger, skill)
    report = (out / "REPORT.md").read_text()
    for step in ledger["steps"]:
        if step["kind"] == "dropped" and step["id"] not in report:
            errors.append(f"REPORT.md does not list dropped step {step['id']}")
    return errors


def archon_checks(out: Path, new_name: str) -> list:
    with tempfile.TemporaryDirectory(prefix="archonify-verify-") as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        shutil.copytree(out / "workflow", root / ".archon" / "workflows" / "archonified" / new_name)
        errors = []
        for cmd in (["archon", "validate", "workflows", new_name], ["archon", "workflow", "test", new_name]):
            p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=600)
            if p.returncode != 0:
                tail = "\n".join((p.stdout + p.stderr).strip().splitlines()[-8:])
                errors.append(f"`{' '.join(cmd)}` failed:\n{tail}")
        return errors


def main() -> int:
    loaded = json.loads(os.environ["INPUTS_LOADED"])
    art = Path(os.environ["ARTIFACTS_DIR"])
    out, new_name = Path(loaded["out_dir"]), loaded["new_name"]
    ledger = json.loads((art / "ledger.json").read_text())
    errors = static_checks(out, new_name, ledger)
    if not errors:
        errors = archon_checks(out, new_name)
    result = {"ok": not errors, "errors": errors}
    (art / "verify.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
