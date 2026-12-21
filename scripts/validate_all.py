"""Run all repository checks with the configured Python environment."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def main():
    commands = [
        [sys.executable, str(SCRIPTS / "check_links.py")],
        [sys.executable, str(SCRIPTS / "validate_examples.py")],
        [sys.executable, str(SCRIPTS / "assembly_checks.py")],
        [sys.executable, str(SCRIPTS / "semantic_checks.py")],
    ]
    for command in commands:
        print(f"\n=== {Path(command[1]).name} ===", flush=True)
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode:
            return result.returncode
    print("\nAll repository checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())