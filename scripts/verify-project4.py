"""Cross-platform Project 4 verification, using the selected Python interpreter."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / ".local-development" / "project4-verification"

def run(command, directory, name):
    print(f"\n--- {name} ---", flush=True)
    with (LOG / f"{name}.log").open("w", encoding="utf-8") as output:
        process = subprocess.Popen(command, cwd=directory, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace")
        for line in process.stdout:
            print(line, end="")
            output.write(line)
        return process.wait() == 0

def coverage_gate(path):
    report = json.loads(path.read_text(encoding="utf-8"))
    failed = False
    for name, stats in [("All Python", report["totals"]), *report["files"].items()]:
        stats = stats.get("summary", stats)
        lines = stats["num_statements"]
        branches = stats["num_branches"]
        line_ratio = stats["covered_lines"] / lines if lines else 1.0
        branch_ratio = stats["covered_branches"] / branches if branches else 1.0
        passed = min(line_ratio, branch_ratio) >= .95
        print(f"{'PASS' if passed else 'FAIL'} {name}: lines {line_ratio:.2%}; branches {branch_ratio:.2%}")
        failed = failed or not passed
    return not failed

def main():
    parser = argparse.ArgumentParser(description="Test Project 4 and measure honest full-source frontend coverage.")
    parser.add_argument("--p4-only", action="store_true",
                        help="Only enforce the new Python and new/modified React coverage gates.")
    parser.add_argument("--p3-live", action="store_true",
                        help="Also run Project 3's existing Java/Docker final verification. Requires Git Bash on Windows.")
    args = parser.parse_args()
    LOG.mkdir(parents=True, exist_ok=True)
    npm = shutil.which("npm")
    if npm is None:
        print("Install Node.js and npm before running verification.")
        return 1
    coverage_json = LOG / "python-coverage.json"
    coverage_json.unlink(missing_ok=True)
    python_pass = run([sys.executable, "-m", "pytest", "project4/tests", "--cov=project4", "--cov-branch",
                       "--cov-config=project4/.coveragerc", "--cov-report=term-missing",
                       f"--cov-report=json:{coverage_json}"], ROOT, "python")
    python_pass = coverage_json.exists() and coverage_gate(coverage_json) and python_pass
    if not (ROOT / "frontend" / "node_modules").exists():
        if not run([npm, "ci"], ROOT / "frontend", "npm-install"):
            return 1
    frontend = ROOT / "frontend"
    p4_pass = run([npm, "run", "coverage:p4", "--", "--coverage.reporter=json-summary",
                   "--coverage.reporter=text"], frontend, "frontend-p4")
    report = frontend / "coverage" / "coverage-summary.json"
    if report.exists():
        shutil.copyfile(report, LOG / "frontend-p4-coverage.json")
    build_pass = run([npm, "run", "build"], frontend, "frontend-build")
    full_pass = True
    if not args.p4_only:
        full_pass = run([npm, "run", "coverage:strict"], frontend, "frontend-all")
        if report.exists():
            shutil.copyfile(report, LOG / "frontend-all-coverage.json")
    p3_pass = True
    if args.p3_live:
        bash = shutil.which("bash")
        p3_pass = bool(bash) and run([bash, "scripts/verify-final-integration.sh"], ROOT, "p3-live")
    print(f"\nPython: {python_pass}; P4 React: {p4_pass}; frontend build: {build_pass}; "
          f"full React coverage: {full_pass if not args.p4_only else 'not gated'}; "
          f"P3 live: {p3_pass if args.p3_live else 'not run'}")
    print(f"Logs: {LOG}")
    return 0 if all((python_pass, p4_pass, build_pass, full_pass, p3_pass)) else 1

if __name__ == "__main__":
    sys.exit(main())
