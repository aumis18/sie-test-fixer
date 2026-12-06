"""Pytest invocation and failure text. The name avoids pytest collecting it as tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def run_pytest(root: Path) -> dict:
    report_path = root / ".sie-pytest.json"
    if report_path.exists():
        report_path.unlink()
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("PYTEST"):
            env.pop(key, None)
    env["PYTHONPATH"] = str((root / "src").resolve())
    # A patch applied in the same second as the first run must not reuse a pyc.
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "sie_fixer.pytest_plugin",
            "--sie-report",
            str(report_path),
            "--tb=short",
            "-q",
            "--override-ini",
            "addopts=",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
        env=env,
    )
    if not report_path.is_file():
        return {
            "exitstatus": proc.returncode,
            "summary": {"passed": 0, "failed": 0, "skipped": 0},
            "tests": [],
            "stdout_tail": proc.stdout[-1500:],
            "stderr_tail": proc.stderr[-1500:],
        }
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    report_path.unlink()
    payload["stdout_tail"] = proc.stdout[-1500:]
    payload["stderr_tail"] = proc.stderr[-1500:]
    return payload


def failure_text(report: dict) -> str:
    messages: list[str] = []
    for row in report.get("tests") or []:
        if row.get("outcome") != "failed":
            continue
        message = (row.get("message") or "").strip()
        if message:
            messages.append(message)
    return "\n".join(messages)[:1800]


def summary_counts(report: dict) -> dict[str, int]:
    summary = report.get("summary") or {}
    return {
        "passed": int(summary.get("passed") or 0),
        "failed": int(summary.get("failed") or 0),
        "skipped": int(summary.get("skipped") or 0),
    }
