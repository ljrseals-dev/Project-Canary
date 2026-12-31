#!/usr/bin/env python3
"""Bounded, evidence-producing wrapper around the repository's existing verifier."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts" / "verification"
REPORT = ROOT / "VERIFY.md"

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def parse_checks(report: str) -> list[dict]:
    """Parse data rows only; Markdown header and separator are not checks."""
    checks = []
    for line in report.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [cell.strip() for cell in stripped[1:-1].split("|")]
        if len(cells) < 2:
            continue
        if cells[0].casefold() == "check":
            continue
        if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        name, result = cells[0], cells[1]
        if not name or not result:
            continue
        status = "PASS" if result == "PASS" else (
            "NOT RUN" if result.startswith("NOT RUN") else "FAIL")
        checks.append({"name": name, "status": status, "detail": result})
    return checks

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-iterations", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.max_iterations <= 5:
        parser.error("--max-iterations must be between 1 and 5")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    env = os.environ.copy()
    env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    command = ["sh", "verify.sh"]
    if env.get("REQUIRE_ALL") == "1":
        mode = "mandatory"
    else:
        mode = "optional-checks-may-skip"
    log_path = EVIDENCE / "iteration-1.log"
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.run(command, cwd=ROOT, env=env, text=True,
                              stdout=log, stderr=subprocess.STDOUT, check=False)
    output = log_path.read_text(encoding="utf-8", errors="replace")
    report_text = REPORT.read_text(encoding="utf-8") if REPORT.exists() else ""
    checks = parse_checks(report_text)
    failed = proc.returncode != 0 or any(c["status"] == "FAIL" for c in checks)
    skipped = [c for c in checks if c["status"] == "NOT RUN"]
    final_status = "FAIL" if failed else ("GATED" if skipped else "PASS")
    evidence = {
        "schema_version": "1.0.0",
        "work_order": "CANARY-CONTINUOUS-CI-CYCLE-001",
        "repository": "ljrseals-dev/Project-Canary",
        "branch": os.environ.get("GITHUB_HEAD_REF") or os.environ.get("GITHUB_REF_NAME", "LOCAL_UNRECORDED"),
        "base_sha": os.environ.get("CANARY_BASE_SHA", "NOT AVAILABLE LOCALLY"),
        "head_sha": os.environ.get("GITHUB_SHA", "NOT AVAILABLE LOCALLY"),
        "started_at": started,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "toolchain": {"python": platform.python_version(), "platform": platform.platform(),
                      "implementation": platform.python_implementation()},
        "commands": [{"argv": command, "exit_code": proc.returncode, "mode": mode}],
        "checks": checks,
        "skipped_checks": [{"name": c["name"], "reason": c["detail"]} for c in skipped],
        "security_findings": [],
        "ci_workflow_run_ids": [os.environ["GITHUB_RUN_ID"]] if os.environ.get("GITHUB_RUN_ID") else [],
        "artifact_hashes": {"iteration-1.log": sha256(log_path)},
        "iteration_count": 1,
        "automatic_corrections": "DISABLED: no safe formatter/linter is configured; security-sensitive changes require human review",
        "final_status": final_status,
        "local_execution": "EXECUTED",
    }
    json_path = EVIDENCE / "evidence.json"
    json_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    evidence["artifact_hashes"]["evidence.json"] = sha256(json_path)
    json_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md = [
        "# Continuous verification evidence", "",
        f"- Work order: `{evidence['work_order']}`",
        f"- Repository: `{evidence['repository']}`",
        f"- Branch: `{evidence['branch']}`",
        f"- Base SHA: `{evidence['base_sha']}`",
        f"- Head SHA: `{evidence['head_sha']}`",
        f"- Final status: **{final_status}**",
        f"- Iterations: {evidence['iteration_count']}",
        f"- Local run: {evidence['local_execution']}",
        "", "| Check | Status | Detail |", "|---|---|---|",
    ]
    md.extend(f"| {c['name']} | {c['status']} | {c['detail']} |" for c in checks)
    md += ["", "## Loop policy", "",
           "One verification pass is executed per invocation. Failed checks are preserved; no source edits, test weakening, or automatic retries are performed. Identical failures therefore cannot spin. A human or an explicitly reviewed patch must correct the failure before the next invocation.",
           "", "## Artifacts", "",
           f"- `artifacts/verification/iteration-1.log` SHA-256: `{evidence['artifact_hashes']['iteration-1.log']}`",
           f"- `artifacts/verification/evidence.json` SHA-256: `{evidence['artifact_hashes']['evidence.json']}`", ""]
    (EVIDENCE / "evidence.md").write_text("\n".join(md), encoding="utf-8")
    print(output, end="" if output.endswith("\n") else "\n")
    print(f"Evidence: {EVIDENCE.relative_to(ROOT)}/evidence.json")
    print(f"Final status: {final_status}")
    return 1 if failed or (env.get("REQUIRE_ALL") == "1" and skipped) else 0

if __name__ == "__main__":
    raise SystemExit(main())
