"""Run the same validation and regression checks locally and in CI."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    ("Validate JSON Schema contracts", [sys.executable, "scripts/validate_json_schema.py"]),
    ("Validate repository data", [sys.executable, "scripts/validate_repository_data.py"]),
    ("Verify NBS evidence ledger", [sys.executable, "scripts/check_evidence_ledger.py"]),
    ("Check research page JavaScript", ["node", "--check", "site/app.js"]),
    ("Run regression tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]),
)


def main() -> int:
    for label, command in CHECKS:
        print(f"\n== {label} ==", flush=True)
        try:
            result = subprocess.run(command, cwd=ROOT, check=False)
        except OSError as error:
            print(f"Could not start check: {error}", file=sys.stderr)
            return 1
        if result.returncode:
            print(f"Check failed: {label}", file=sys.stderr)
            return result.returncode
    print("\nAll repository checks passed.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
