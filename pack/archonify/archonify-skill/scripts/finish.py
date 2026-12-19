"""Copy the ledger into the result, commit the result where it lives, and install it.

Inputs (env): INPUTS_LOADED (load_skill JSON), INPUTS_INSTALL ("true"/"false"), ARTIFACTS_DIR, PACK_DIR.
Prints {committed, installed, out_dir}.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def main() -> int:
    loaded = json.loads(os.environ["INPUTS_LOADED"])
    out = Path(loaded["out_dir"])
    art = Path(os.environ["ARTIFACTS_DIR"])
    shutil.copy2(art / "ledger.json", out / "ledger.json")

    committed = False
    top = git("rev-parse", "--show-toplevel", cwd=out)
    if top.returncode == 0:
        git("add", "--", str(out), cwd=out)
        c = git("commit", "-m", f"feat: archonify {loaded['name']} into {loaded['new_name']}", "--", str(out), cwd=out)
        committed = c.returncode == 0
        if not committed and "nothing" not in (c.stdout + c.stderr):
            print(f"commit failed: {c.stderr.strip()}", file=sys.stderr)
            return 1

    installed = False
    if os.environ.get("INPUTS_INSTALL", "true").lower() == "true":
        p = subprocess.run([sys.executable, str(Path(os.environ["PACK_DIR"]) / ".shared" / "install.py"), str(out)],
                           capture_output=True, text=True)
        if p.returncode != 0:
            print(f"install failed: {p.stderr.strip()}", file=sys.stderr)
            return 1
        print(p.stdout, file=sys.stderr)
        installed = True
    print(json.dumps({"committed": committed, "installed": installed, "out_dir": str(out)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
