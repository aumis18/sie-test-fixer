"""Abstain when retrieval is a weak tie or the patch leaves the shortlist."""

import json
from pathlib import Path

from sie_fixer.abstain import abstain_reason

FIXTURES = Path(__file__).parent / "fixtures" / "abstain_cases.json"


def test_abstain_fixtures():
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    assert len(cases) >= 4
    for case in cases:
        reason = abstain_reason(
            scores=case["scores"],
            chunk_ids=case["chunk_ids"],
            edits=case["edits"],
            margin_floor=case["margin_floor"],
            top_score_floor=case["top_score_floor"],
            candidate_k=6,
            score_model=case.get("score_model"),
        )
        expected = case["expect"]
        if expected is None:
            assert reason is None, case["name"]
            continue
        assert reason is not None, case["name"]
        assert expected in reason.lower(), (case["name"], reason)
        assert "not patching" in reason.lower()
