"""Warm-up calls each configured model once. The fake client never hits the network."""

import subprocess
import sys
from pathlib import Path

from sie_fixer.fakes import FakePerception
from sie_fixer.warmup import warmup

ROOT = Path(__file__).resolve().parents[1]


def test_warmup_calls_encode_score_and_extract():
    perception = FakePerception()
    rows = warmup(perception, provision_timeout_s=900)
    assert [row["call"] for row in rows] == ["encode", "score", "extract"]
    assert [row["model"] for row in rows] == ["fake-encoder", "fake-reranker", "fake-extractor"]
    assert all(row["seconds"] >= 0 for row in rows)
    encode, score, extract = perception.calls
    assert encode == ("encode", {"texts": ["warm up"], "provision_timeout_s": 900})
    assert score[0] == "score"
    assert score[1]["query"] == "warm up"
    assert score[1]["items"] == [("warm-up", "warm up")]
    assert score[1]["provision_timeout_s"] == 900
    assert extract[0] == "extract"
    assert extract[1]["provision_timeout_s"] == 900
    assert "Warm up" in extract[1]["text"]


def test_warmup_import_does_not_load_the_chat_client():
    code = (
        "import sie_fixer.warmup, sys; "
        "assert 'sie_fixer.llm' not in sys.modules; "
        "assert 'httpx' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True, cwd=ROOT)


def test_live_env_sets_serverless_models_without_clobbering_overrides():
    script = ROOT / "scripts" / "live_env.sh"
    proc = subprocess.run(
        ["bash", "-c", f'source "{script}" && printf "%s" "$SIE_ENCODE_MODEL|$SIE_SCORE_MODEL|$SIE_EXTRACT_MODEL|$SIE_FIXER_SIE"'],
        check=True,
        capture_output=True,
        text=True,
    )
    assert proc.stdout == (
        "Snowflake/snowflake-arctic-embed-l-v2.0|Qwen/Qwen3-Reranker-0.6B|urchade/gliner_multi-v2.1|real"
    )
    proc = subprocess.run(
        [
            "bash",
            "-c",
            f'export SIE_ENCODE_MODEL=custom-embed; source "{script}"; printf "%s" "$SIE_ENCODE_MODEL"',
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert proc.stdout == "custom-embed"
