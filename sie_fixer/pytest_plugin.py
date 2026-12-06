"""Pytest plugin that writes a JSON report for the fixer. Not a test module."""

from __future__ import annotations

import json
from pathlib import Path

import pytest


class _Collector:
    def __init__(self) -> None:
        self.rows: list[dict[str, object]] = []

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == "teardown":
            return
        if report.when == "setup" and report.outcome == "passed":
            return
        message = ""
        longrepr = ""
        if report.longrepr is not None:
            longrepr = str(report.longrepr)
            crash = getattr(report.longrepr, "reprcrash", None)
            if crash is not None and getattr(crash, "message", None):
                message = str(crash.message)
            elif report.outcome == "failed":
                message = longrepr.splitlines()[0][:500] if longrepr else ""
        self.rows.append(
            {
                "nodeid": report.nodeid,
                "when": report.when,
                "outcome": report.outcome,
                "message": message,
                "longrepr": longrepr[:4000],
                "duration_s": round(float(report.duration or 0), 4),
            }
        )


def pytest_configure(config: pytest.Config) -> None:
    collector = _Collector()
    config.pluginmanager.register(collector, "sie-fixer-collector")
    config._sie_fixer_collector = collector  # type: ignore[attr-defined]


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    raw = session.config.getoption("sie_report")
    if not raw:
        return
    collector: _Collector = session.config._sie_fixer_collector  # type: ignore[attr-defined]
    summary = {"passed": 0, "failed": 0, "skipped": 0}
    seen: set[str] = set()
    for row in collector.rows:
        if row["when"] != "call":
            if row["outcome"] == "failed" and row["nodeid"] not in seen:
                summary["failed"] += 1
                seen.add(str(row["nodeid"]))
            continue
        outcome = str(row["outcome"])
        summary[outcome] = summary.get(outcome, 0) + 1
        seen.add(str(row["nodeid"]))
    payload = {"exitstatus": exitstatus, "summary": summary, "tests": collector.rows}
    Path(raw).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--sie-report", action="store", default=None)
