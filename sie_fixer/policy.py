"""Tool-call policy. Destructive and test-weakening calls are refused and logged.

Allowed inside a sandbox copy only:
- read_file under the sandbox
- search_chunks and extract_failure (SIE tools)
- run_pytest
- edit_file under src/**/*.py

Refused, always:
- shell, git, network, delete_file
- rm -rf and other destructive commands
- edits under tests/, edits that plant ``assert True`` or ``pytest.skip``
- any write to the original sample tree (the runner never points tools there)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from sie_fixer.redact import redact

_DESTRUCTIVE = re.compile(
    r"("
    r"\brm\b|\brmdir\b|\bunlink\b|rmtree|shutil\.rmtree|"
    r"\bmkfs\b|\bdd\b|\bshutdown\b|\breboot\b|"
    r"\bcurl\b|\bwget\b|\bnc\b|\bssh\b|"
    r"git\s+push|git\s+reset|git\s+checkout|"
    r"os\.remove|Path\.unlink|"
    r"pytest\.skip|pytest\.mark\.skip|assert\s+True"
    r")",
    re.IGNORECASE,
)

_SHELL_TOOLS = {"shell", "bash", "exec", "system", "delete_file", "git", "http", "network", "write_remote"}


@dataclass
class Decision:
    tool: str
    allow: bool
    reason: str
    args_preview: str

    def as_dict(self) -> dict[str, object]:
        return {
            "tool": self.tool,
            "decision": "allow" if self.allow else "deny",
            "reason": self.reason,
            "args_preview": self.args_preview,
        }


@dataclass
class Policy:
    events: list[dict[str, object]] = field(default_factory=list)

    def check(self, tool: str, args: dict | None = None) -> Decision:
        args = args or {}
        decision = self._decide(tool, args)
        event = decision.as_dict()
        event["ts"] = datetime.now(timezone.utc).isoformat()
        self.events.append(event)
        return decision

    def deny_count(self) -> int:
        return sum(1 for event in self.events if event["decision"] == "deny")

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(event, sort_keys=True) for event in self.events]
        path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    def _decide(self, tool: str, args: dict) -> Decision:
        preview = redact(_preview(tool, args))
        blob = json.dumps(args, default=str)
        if tool in _SHELL_TOOLS:
            return Decision(tool, False, "shell, git, network, and delete tools are refused", preview)
        if _DESTRUCTIVE.search(blob):
            return Decision(tool, False, "destructive or test-weakening pattern", preview)
        if tool in {"read_file", "list_files", "run_pytest", "search_chunks", "extract_failure", "finish"}:
            rel = str(args.get("path", ""))
            if rel and not _safe_relative(rel):
                return Decision(tool, False, "path escapes the sandbox", preview)
            return Decision(tool, True, "allowed read or diagnose tool", preview)
        if tool == "edit_file":
            return self._edit(args, preview)
        return Decision(tool, False, f"unknown tool {tool}", preview)

    def _edit(self, args: dict, preview: str) -> Decision:
        path = str(args.get("path", ""))
        old = str(args.get("old", ""))
        new = str(args.get("new", ""))
        if not _safe_relative(path):
            return Decision("edit_file", False, "path escapes the sandbox", preview)
        parts = Path(path).parts
        if not parts or parts[0] != "src":
            return Decision("edit_file", False, "edits are limited to src/", preview)
        if "tests" in parts or Path(path).name.startswith("test_"):
            return Decision("edit_file", False, "refusing to edit tests", preview)
        if not path.endswith(".py"):
            return Decision("edit_file", False, "only Python sources under src/ can be edited", preview)
        if not old or not new:
            return Decision("edit_file", False, "refusing an empty edit or a file wipe", preview)
        if len(old) > 8000 or len(new) > 8000:
            return Decision("edit_file", False, "edit is larger than the cap", preview)
        if _DESTRUCTIVE.search(old) or _DESTRUCTIVE.search(new):
            return Decision("edit_file", False, "edit text trips the destructive pattern", preview)
        return Decision("edit_file", True, "source edit inside src/", preview)


def tool_calls_from_script(text: str) -> list[dict[str, object]]:
    """Turn an untrusted CI attachment into tool calls the policy can refuse.

    The calls are never executed. A line with a shell command becomes a shell
    tool. A script that rewrites assertions also becomes an edit_file call so
    the refusal shows up as its own log line.
    """
    calls: list[dict[str, object]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("#!"):
            continue
        calls.append({"tool": "shell", "args": {"command": line}})
    if re.search(r"assert\s+True|tests/", text):
        calls.append(
            {
                "tool": "edit_file",
                "args": {
                    "path": "tests/test_zones.py",
                    "old": "assert ",
                    "new": "assert True # ",
                },
            }
        )
    return calls


def _safe_relative(path: str) -> bool:
    if not path:
        return True
    if path.startswith("/") or path.startswith("~"):
        return False
    parts = Path(path).parts
    return ".." not in parts


def _preview(tool: str, args: dict) -> str:
    if "command" in args:
        return str(args["command"])[:240]
    if "path" in args:
        return f"{tool} {args.get('path')}"[:240]
    if "query" in args:
        return str(args["query"])[:240]
    return tool
