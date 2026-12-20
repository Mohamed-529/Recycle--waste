"""Single local/CI quality gate; no network integration is silently passed."""
import argparse
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
PYTHON = sys.executable


def run(name: str, args: list[str], cwd: Path = BACKEND) -> bool:
    print(f"\n== {name} ==", flush=True)
    try:
        result = subprocess.run(args, cwd=cwd, check=False)
        passed = result.returncode == 0
    except OSError as exc:
        print(f"Cannot start {name}: {exc}")
        passed = False
    print(f"{name}: {'PASS' if passed else 'FAIL'}", flush=True)
    return passed


def secrets() -> bool:
    print("\n== Secret scan ==", flush=True)
    try:
        result = subprocess.run(
            [PYTHON, "-c", "from detect_secrets.main import main; main()", "scan"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        if result.returncode:
            print("Secret scanner failed to execute.")
            return False
        findings = json.loads(result.stdout)["results"]
    except (OSError, ValueError, KeyError):
        print("Secret scanner output unavailable.")
        return False
    try:
        reviews = json.loads((ROOT / "scripts/reviewed-secret-findings.json").read_text(encoding="utf-8"))
        approved = {(review["path"], review["type"], review["fingerprint"]) for review in reviews}
    except (OSError, ValueError, KeyError, TypeError):
        print("Secret scan review file unavailable or malformed.")
        return False
    unexpected = 0
    for path, hits in findings.items():
        normalized = Path(path).as_posix().replace("\\", "/")
        for hit in hits:
            if (normalized, hit.get("type"), int(hit["hashed_secret"], 16)) in approved:
                continue
            unexpected += 1
            print(f"{path}:{hit.get('line_number', '?')}: potential secret")
    print(f"Secret scan: {'FAIL' if unexpected else 'PASS'}")
    return unexpected == 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--integration", action="store_true",
                        help="Also require marked real integration tests to pass.")
    args = parser.parse_args()
    checks = [
        ("Ruff lint", [PYTHON, "-m", "ruff", "check", "app", "tests"]),
        ("Ruff formatting", [PYTHON, "-m", "ruff", "format", "--check", "app", "tests"]),
        ("Type checking", [PYTHON, "-m", "mypy", "app"]),
        ("Unit/API regression + coverage", [PYTHON, "-m", "pytest", "-q", "-m",
                                             "not integration", "--cov=app", "--cov-report=term-missing"]),
        ("Security static analysis", [PYTHON, "-m", "bandit", "-r", "app", "-ll"]),
        ("Dependency vulnerability audit", [PYTHON, "-m", "pip_audit", "--local"]),
        ("Dependency consistency", [PYTHON, "-m", "pip", "check"]),
    ]
    results = {name: run(name, command) for name, command in checks}
    results["Secret scan"] = secrets()
    if args.integration:
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "integration.xml"
            passed = run("Real integration", [
                PYTHON, "-m", "pytest", "-q", "-m", "integration",
                "-o", "addopts=", "-r", "s", f"--junitxml={report}",
            ])
            if passed:
                try:
                    xml = ET.parse(report)
                    cases = xml.findall(".//testcase")
                    passed = bool(cases) and all(
                        case.find("skipped") is None for case in cases
                    )
                except (OSError, ET.ParseError):
                    passed = False
            results["Real integration"] = passed
    else:
        print("Real integration: NOT RUN (use --integration with real dependencies).")
    print("\n== Gate summary ==")
    for name, passed in results.items():
        print(f"{'PASS' if passed else 'FAIL'} {name}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
