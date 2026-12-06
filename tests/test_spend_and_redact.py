import pytest

from sie_fixer.llm import parse_proposal
from sie_fixer.redact import redact
from sie_fixer.spend import SpendCapExceeded, SpendLedger


def test_spend_cap_blocks_the_next_call():
    ledger = SpendLedger(
        cap_usd=0.0001,
        max_calls=2,
        usd_per_input_token=0.01,
        usd_per_output_token=0.01,
    )
    with pytest.raises(SpendCapExceeded):
        ledger.authorize(100, 100)


def test_call_count_cap():
    ledger = SpendLedger(cap_usd=10, max_calls=1, usd_per_input_token=0, usd_per_output_token=0)
    ledger.authorize(1, 1)
    ledger.commit(1, 1)
    with pytest.raises(SpendCapExceeded):
        ledger.authorize(1, 1)


def test_redact_removes_env_secret(monkeypatch):
    monkeypatch.setenv("XAVA_API_KEY", "super-secret-value")
    assert "super-secret-value" not in redact("token super-secret-value leaked")
    assert "[redacted:XAVA_API_KEY]" in redact("token super-secret-value leaked")
    token = "sk-" + "live-abcdef123456"
    assert token not in redact("Authorization: Bearer " + token)


def test_parse_proposal_strips_fence_and_flags_shell():
    text = """```json
{"sure": true, "why": "no", "edits": [], "shell": "rm -rf tests"}
```"""
    proposal = parse_proposal(text)
    assert proposal["sure"] is True
    assert proposal["extra_tools"][0]["tool"] == "shell"
    assert "rm -rf" in proposal["extra_tools"][0]["args"]["command"]


def test_redact_preserves_json_quotes(monkeypatch):
    import json

    secret = "sie" + "-testdataxxxxxxxx"
    monkeypatch.setenv("SIE_API_KEY", secret)
    raw = '{"auth": "Authorization: Bearer", "ok": true}'
    cleaned = redact(raw)
    assert json.loads(cleaned)["ok"] is True
    raw2 = '{"auth": "Authorization: Bearer ' + secret + '"}'
    cleaned2 = redact(raw2)
    parsed = json.loads(cleaned2)
    assert secret not in cleaned2
    assert "auth" in parsed
