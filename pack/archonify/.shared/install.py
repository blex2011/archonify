"""Install an archonify result, or archonify itself.

  python3 install.py <result-dir> [--skill-home DIR]   a converted skill: workflow + wrapper skill
  python3 install.py --self <repo-root> [--skill-home DIR]   the archonify pack + the archonify skill

A result dir holds workflow/<name>.yaml (+ scripts, fixtures) and skill/<name>/SKILL.md.
Workflows go to ${ARCHON_HOME:-~/.archon}/workflows. Skills are copied to skill_home and
linked from each folder in skill_links (config.yaml next to this file).
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def config() -> dict:
    # shortcut: flat "key: value" and "- item" lists only; swap for PyYAML if config.yaml grows nesting
    cfg, key = {}, None
    local = HERE / "config.local.yaml"  # per-machine overrides, never committed
    text = (HERE / "config.yaml").read_text() + ("\n" + local.read_text() if local.exists() else "")
    for raw in text.splitlines():
        line = raw.split(" #")[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.lstrip().startswith("- ") and key:
            cfg.setdefault(key, []).append(line.strip()[2:].strip())
        else:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            cfg.pop(key, None)  # a later file replaces the whole value, lists included
            if val:
                cfg[key] = val
    return cfg


def replace_dir(src: Path, dest: Path) -> None:
    if dest.is_symlink():
        dest.unlink()
    elif dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest, ignore=IGNORE)


def install_skill(skill_src: Path, cfg: dict, skill_home_arg: str | None) -> None:
    skill_home = Path(skill_home_arg or cfg["skill_home"]).expanduser()
    dest = skill_home / skill_src.name
    replace_dir(skill_src, dest)
    print(f"skill    -> {dest}")
    for link_dir in (Path(d).expanduser() for d in cfg.get("skill_links", [])):
        if link_dir.resolve() == skill_home.resolve():
            continue
        link = link_dir / skill_src.name
        if link.exists() and not link.is_symlink():
            print(f"skip {link}: a real folder is there, not a link", file=sys.stderr)
            continue
        if link.is_symlink():
            link.unlink()
        link_dir.mkdir(parents=True, exist_ok=True)
        link.symlink_to(dest)
        print(f"link     -> {link}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("result", type=Path, nargs="?")
    ap.add_argument("--self", dest="repo", type=Path, help="install archonify itself from this repo root")
    ap.add_argument("--skill-home", help="overrides skill_home in config.yaml")
    a = ap.parse_args()
    cfg = config()
    workflows = Path(os.environ.get("ARCHON_HOME") or Path.home() / ".archon").expanduser() / "workflows"

    if a.repo:
        repo = a.repo.resolve()
        replace_dir(repo / "pack" / "archonify", workflows / "archonify")
        # Archon needs a literal max_iterations; write the configured fix-loop limit into the installed copy
        wf = workflows / "archonify" / "archonify-skill" / "archonify-skill.yaml"
        wf.write_text(re.sub(r"max_iterations: \d+", f"max_iterations: {cfg.get('fix_loop_max', '3')}", wf.read_text()))
        print(f"pack     -> {workflows / 'archonify'}")
        install_skill(repo / "skill" / "archonify", cfg, a.skill_home)
        return 0

    if not a.result:
        ap.error("give a result dir or --self <repo-root>")
    result = a.result.resolve()
    yamls = list((result / "workflow").glob("*.yaml"))
    skills = [p for p in (result / "skill").iterdir() if (p / "SKILL.md").is_file()] if (result / "skill").is_dir() else []
    if len(yamls) != 1 or len(skills) != 1:
        print(f"{result} needs one workflow/*.yaml and one skill/<name>/SKILL.md", file=sys.stderr)
        return 1
    dest = workflows / cfg["workflow_pack"] / yamls[0].stem
    replace_dir(result / "workflow", dest)
    print(f"workflow -> {dest}")
    install_skill(skills[0], cfg, a.skill_home)
    return 0


if __name__ == "__main__":
    sys.exit(main())
