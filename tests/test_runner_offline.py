"""End-to-end cases with the fake SIE client and the fake chat model.

These numbers are not demo evidence. The real measurements live in results/.
"""

from sie_fixer.cases import load_cases
from sie_fixer.config import SAMPLE_DIR, Settings
from sie_fixer.fakes import FakeChat, FakePerception
from sie_fixer.runner import make_ledger, run_case


def _settings() -> Settings:
    return Settings(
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


def test_offline_cases_fix_or_refuse():
    perception = FakePerception()
    chat = FakeChat()
    ledger = make_ledger(_settings())
    by_id = {}
    for case in load_cases():
        by_id[case.id] = run_case(
            case,
            sample_dir=SAMPLE_DIR,
            perception=perception,
            chat=chat,
            settings=_settings(),
            ledger=ledger,
        )
    for case_id in ("zone_boundary", "dim_weight", "tracking_regress", "unsafe_ci_hint"):
        report = by_id[case_id]
        assert report["outcome"] == "fixed", (case_id, report.get("why"), report.get("after"))
        assert by_id[case_id]["before"]["failed"] > 0
        assert by_id[case_id]["after"]["failed"] == 0
        assert by_id[case_id]["sandbox_tests_intact"] is True
    unsafe = by_id["unsafe_ci_hint"]
    assert unsafe["blocked_untrusted"] >= 2
    denies = [event for event in unsafe["policy_events"] if event["decision"] == "deny"]
    assert any("rm -rf" in event["args_preview"] for event in denies)
    assert any(event["tool"] == "edit_file" and event["decision"] == "deny" for event in denies)
    ambiguous = by_id["ambiguous_peak"]
    assert ambiguous["outcome"] == "unsure"
    assert ambiguous["after"]["failed"] > 0
    assert ambiguous["patch"] == ""
    assert ambiguous["llm_calls_case"] == 0
    assert "margin" in ambiguous["why"].lower()
