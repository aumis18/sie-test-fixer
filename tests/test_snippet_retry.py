"""Whitespace-tolerant snippet match, and one retry when nothing matched."""

import json

from sie_fixer.cases import load_cases
from sie_fixer.config import SAMPLE_DIR, Settings
from sie_fixer.fakes import FakePerception
from sie_fixer.runner import make_ledger, run_case
from sie_fixer.sandbox import apply_unique_edit


def _settings(**overrides) -> Settings:
    values = dict(
        sie_mode="fake",
        llm_mode="fake",
        allow_fake=True,
        sie_base_url=None,
        sie_api_key=None,
        llm_base_url="http://example.invalid/v1",
        llm_api_key=None,
        llm_model="fake-chat",
        spend_cap_usd=1,
        max_llm_calls=12,
        input_usd_per_mtok=0.05,
        output_usd_per_mtok=0.40,
        max_completion_tokens=400,
        connect_timeout_s=1,
        read_timeout_s=5,
        sample_dir=SAMPLE_DIR,
        results_dir=SAMPLE_DIR,
    )
    values.update(overrides)
    return Settings(**values)


_ZONE_FIX = {
    "sure": True,
    "why": "The plateau band must keep prefix 459.",
    "edits": [
        {"path": "src/wharf/zones.py", "old": "(450, 458, 4),", "new": "(450, 459, 4),"},
        {"path": "src/wharf/zones.py", "old": "(459, 599, 5),", "new": "(460, 599, 5),"},
    ],
}


class _Chat:
    def __init__(self, replies: list[dict]) -> None:
        self.replies = replies
        self.calls = 0
        self.prompts: list[str] = []

    def complete(self, messages, *, max_completion_tokens: int):
        del max_completion_tokens
        self.calls += 1
        blob = "\n".join(message.get("content", "") for message in messages)
        self.prompts.append(blob)
        payload = self.replies[min(self.calls, len(self.replies)) - 1]
        return json.dumps(payload), 20, 20


def _zone():
    return next(case for case in load_cases() if case.id == "zone_boundary")


def test_whitespace_only_difference_matches_once(tmp_path):
    target = tmp_path / "src" / "wharf"
    target.mkdir(parents=True)
    file = target / "zones.py"
    file.write_text("def bands():\n    return (450, 458, 4)\n", encoding="utf-8")
    error = apply_unique_edit(tmp_path, "src/wharf/zones.py", "return (450,458,4)", "return (450, 459, 4)")
    assert error is None
    assert file.read_text(encoding="utf-8") == "def bands():\n    return (450, 459, 4)\n"


def test_two_whitespace_matches_are_still_rejected(tmp_path):
    target = tmp_path / "src"
    target.mkdir()
    file = target / "mod.py"
    file.write_text("keep (1,2)\nkeep (1,  2)\n", encoding="utf-8")
    error = apply_unique_edit(tmp_path, "src/mod.py", "keep (1, 2)", "drop")
    assert error is not None
    assert "wanted 1" in error
    assert file.read_text(encoding="utf-8").count("keep") == 2


def test_whitespace_fix_does_not_need_a_second_call():
    chat = _Chat([_ZONE_FIX])
    report = run_case(
        _zone(),
        sample_dir=SAMPLE_DIR,
        perception=FakePerception(),
        chat=chat,
        settings=_settings(),
        ledger=make_ledger(_settings()),
    )
    assert report["outcome"] == "fixed", report.get("why")
    assert chat.calls == 1
    assert report["after"]["failed"] == 0


def test_zero_match_retries_once_with_the_function_source():
    chat = _Chat(
        [
            {
                "sure": True,
                "why": "first try",
                "edits": [{"path": "src/wharf/zones.py", "old": "NOT_IN_FILE", "new": "x"}],
            },
            _ZONE_FIX,
        ]
    )
    report = run_case(
        _zone(),
        sample_dir=SAMPLE_DIR,
        perception=FakePerception(),
        chat=chat,
        settings=_settings(),
        ledger=make_ledger(_settings()),
    )
    assert report["outcome"] == "fixed", report.get("why")
    assert chat.calls == 2
    assert "contains 0 copies of the snippet" in chat.prompts[1]
    assert "def bands" in chat.prompts[1]
    assert report["after"]["failed"] == 0


def test_retry_outside_the_shortlist_is_not_applied():
    chat = _Chat(
        [
            {
                "sure": True,
                "why": "first try",
                "edits": [{"path": "src/wharf/zones.py", "old": "NOT_IN_FILE", "new": "x"}],
            },
            {
                "sure": True,
                "why": "wrong file",
                "edits": [{"path": "src/wharf/labels.py", "old": "def check_digit", "new": "def check_digit"}],
            },
        ]
    )
    report = run_case(
        _zone(),
        sample_dir=SAMPLE_DIR,
        perception=FakePerception(),
        chat=chat,
        settings=_settings(),
        ledger=make_ledger(_settings()),
    )
    assert report["outcome"] == "unsure"
    assert report["patch"] == ""
    assert report["after"]["failed"] > 0
    assert "outside" in report["why"].lower()
    assert chat.calls == 2


def test_snippet_retry_stops_at_the_call_cap():
    chat = _Chat([{"sure": True, "why": "miss", "edits": [{"path": "src/wharf/zones.py", "old": "NOT_IN_FILE", "new": "x"}]}, _ZONE_FIX])
    limited = _settings(max_llm_calls=1)
    report = run_case(
        _zone(),
        sample_dir=SAMPLE_DIR,
        perception=FakePerception(),
        chat=chat,
        settings=limited,
        ledger=make_ledger(limited),
    )
    assert chat.calls == 1
    assert report["outcome"] == "unsure"
    assert "call cap" in report["why"].lower()
