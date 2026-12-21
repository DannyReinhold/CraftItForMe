"""Run the complete headless repository validation with the configured Python."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def run(command: list[str], workspace: str) -> int:
    print(f"\n=== {Path(command[-1]).name} ===", flush=True)
    environment = os.environ.copy()
    environment["CRAFTITFORME_WORKSPACE"] = workspace
    result = subprocess.run(command, cwd=ROOT, env=environment)
    return result.returncode


def main() -> int:
    # Native Tk/VTK rendering requires a desktop session. Set
    # CRAFTITFORME_RUN_VIEWER=1 to include the marked viewer tests locally.
    pytest_args = [sys.executable, "-m", "pytest", "-q"]
    if os.environ.get("CRAFTITFORME_RUN_VIEWER") != "1":
        pytest_args.extend(["-m", "not viewer"])
    commands = [
        pytest_args,
        [sys.executable, str(SCRIPTS / "check_links.py")],
        [sys.executable, str(SCRIPTS / "validate_examples.py")],
        [sys.executable, str(SCRIPTS / "assembly_checks.py")],
        [sys.executable, str(SCRIPTS / "semantic_checks.py")],
    ]
    with tempfile.TemporaryDirectory(prefix="craftitfor-me-validation-") as workspace:
        for command in commands:
            returncode = run(command, workspace)
            if returncode:
                return returncode
    print("\nAll repository checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
