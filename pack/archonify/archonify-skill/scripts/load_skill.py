"""Load a skill folder into one line-numbered source file, and compute names and paths.

Inputs (env): INPUTS_SKILL_PATH, INPUTS_OUT_ROOT, PACK_DIR, ARTIFACTS_DIR.
Writes $ARTIFACTS_DIR/source.md. Prints one JSON object.
"""
import json
import os
import re
import sys
from pathlib import Path

TEXT = {".md", ".txt", ".py", ".sh", ".ts", ".js", ".json", ".yaml", ".yml", ".tmpl"}
MAX_FILE_BYTES = 200_000


def cfg_value(key: str) -> str:
    shared = Path(os.environ["PACK_DIR"]) / ".shared"
    found = ""
    for f in (shared / "config.yaml", shared / "config.local.yaml"):  # local file wins
        m = re.search(rf"^{key}:\s*(\S+)", f.read_text(), re.M) if f.exists() else None
        found = m.group(1) if m else found
    return found


def main() -> int:
    skill = Path(os.environ["INPUTS_SKILL_PATH"]).expanduser().resolve()
    main_file = skill / "SKILL.md"
    if not main_file.is_file():
        print(f"no SKILL.md in {skill}", file=sys.stderr)
        return 1
    m = re.search(r"^name:\s*(.+)$", main_file.read_text(), re.M)
    name = (m.group(1).strip().strip("'\"") if m else skill.name)
    files = [main_file] + sorted(p for p in skill.rglob("*") if p.is_file() and p != main_file
                                 and p.suffix in TEXT and p.stat().st_size <= MAX_FILE_BYTES
                                 and not any(part.startswith(".") for part in p.relative_to(skill).parts))
    art = Path(os.environ["ARTIFACTS_DIR"])
    art.mkdir(parents=True, exist_ok=True)
    total_lines, chars, chunks = 0, 0, []
    for f in files:
        lines = f.read_text(errors="replace").splitlines()
        total_lines += len(lines) if f == main_file else 0
        chars += sum(len(x) + 1 for x in lines)
        rel = f.relative_to(skill)
        chunks.append(f"===== FILE {rel} =====\n" + "\n".join(f"{i:>5}| {x}" for i, x in enumerate(lines, 1)))
    (art / "source.md").write_text("\n\n".join(chunks) + "\n")
    out_root = Path(os.environ.get("INPUTS_OUT_ROOT") or Path.cwd() / "generated").expanduser().resolve()
    new_name = name + cfg_value("wrapper_suffix")
    print(json.dumps({
        "name": name, "new_name": new_name, "skill_path": str(skill),
        "skill_md_lines": total_lines, "files": [str(f.relative_to(skill)) for f in files],
        "est_tokens": chars // 4, "out_dir": str(out_root / name),
        "min_steps": int(cfg_value("min_steps") or 3),
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
