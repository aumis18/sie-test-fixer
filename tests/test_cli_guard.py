from sie_sdk.client._shared import SIE_SERVERLESS_BASE_URL, resolve_base_url

from sie_fixer.cli import main
from sie_fixer.config import load_settings


def test_fake_mode_requires_the_flag(monkeypatch):
    monkeypatch.setenv("SIE_FIXER_SIE", "fake")
    assert main(["doctor"]) == 2


def test_doctor_fake_does_not_claim_demo_evidence(monkeypatch, capsys):
    monkeypatch.delenv("SIE_FIXER_SIE", raising=False)
    monkeypatch.delenv("SIE_API_KEY", raising=False)
    assert main(["doctor", "--allow-fake"]) == 0
    out = capsys.readouterr().out
    assert "demo_evidence: false" in out
    assert "fake-encoder" in out


def test_unset_base_url_selects_serverless(monkeypatch, tmp_path):
    monkeypatch.setenv("SIE_API_KEY", "unit-test-key")
    monkeypatch.setenv("XAVA_API_KEY", "unit-test-chat")
    monkeypatch.delenv("SIE_BASE_URL", raising=False)
    monkeypatch.setenv("SIE_FIXER_RESULTS_DIR", str(tmp_path / "live"))
    settings = load_settings()
    assert settings.sie_base_url is None
    assert settings.sie_api_key == "unit-test-key"
    assert settings.llm_api_key == "unit-test-chat"
    assert settings.results_dir == tmp_path / "live"
    assert resolve_base_url(None, settings.sie_api_key) == SIE_SERVERLESS_BASE_URL
    assert SIE_SERVERLESS_BASE_URL == "https://api.superlinked.com"
