"""Build one context-save test repo from cases.json into a fresh temp folder.

Usage: python3 make_fixture.py <case> -> prints the repo path.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CASES = Path(__file__).parent / "fixtures" / "context-save" / "cases.json"
GIT = ["git", "-c", "user.email=fixture@example.invalid", "-c", "user.name=fixture"]


def write(root: Path, files: dict) -> None:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def build(case: str) -> Path:
    spec = json.loads(CASES.read_text())[case]
    root = Path(tempfile.mkdtemp(prefix=f"archonify-{case}-"))
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for c in spec["commits"]:
        write(root, c["files"])
        subprocess.run(GIT + ["-C", str(root), "add", "-A"], check=True)
        subprocess.run(GIT + ["-C", str(root), "commit", "-qm", c["msg"]], check=True)
    write(root, spec.get("staged", {}))
    if spec.get("staged"):
        subprocess.run(GIT + ["-C", str(root), "add", *spec["staged"]], check=True)
    write(root, spec.get("dirty", {}))
    write(root, spec.get("untracked", {}))
    return root


if __name__ == "__main__":
    print(build(sys.argv[1]))
