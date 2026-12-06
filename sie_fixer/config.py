"""Runtime settings and the SIE model ids the demo actually calls.

SIE models (self-hosted CPU or Serverless, same ids):

- encode: ``sentence-transformers/all-MiniLM-L6-v2`` in ``sie_fixer/perception.py``
  ``RealPerception.encode``
- score: ``cross-encoder/ms-marco-MiniLM-L-6-v2`` in ``sie_fixer/perception.py``
  ``RealPerception.score``
- extract: ``urchade/gliner_multi-v2.1`` in ``sie_fixer/perception.py``
  ``RealPerception.extract``

Override with SIE_ENCODE_MODEL, SIE_SCORE_MODEL, SIE_EXTRACT_MODEL.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = REPO_ROOT / "sample"
CASES_DIR = REPO_ROOT / "cases"
RESULTS_DIR = REPO_ROOT / "results"

ENCODE_MODEL = os.environ.get("SIE_ENCODE_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
SCORE_MODEL = os.environ.get("SIE_SCORE_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
EXTRACT_MODEL = os.environ.get("SIE_EXTRACT_MODEL", "urchade/gliner_multi-v2.1")
EXTRACT_LABELS = (
    "exception",
    "file",
    "function",
    "postal code",
    "weight",
    "money amount",
)

# Absolute rerank gap below which the agent abstains. Unset means "per model"
# (see sie_fixer.abstain.resolve_margin_floor): 0.05 for MiniLM logits, 0 for
# saturated Qwen3-Reranker probabilities. Set 0 to disable the absolute gate.
_ABSTAIN_MARGIN_RAW = os.environ.get("SIE_FIXER_ABSTAIN_MARGIN", "").strip()
ABSTAIN_SCORE_MARGIN = float(_ABSTAIN_MARGIN_RAW) if _ABSTAIN_MARGIN_RAW else None
# Absolute top-score floor. Unset means off, so negative cross-encoder logits
# can still patch. Set SIE_FIXER_ABSTAIN_TOP_SCORE to enable it.
_ABSTAIN_TOP_RAW = os.environ.get("SIE_FIXER_ABSTAIN_TOP_SCORE", "").strip()
ABSTAIN_TOP_SCORE = float(_ABSTAIN_TOP_RAW) if _ABSTAIN_TOP_RAW else None
# How many reranked chunks count as "the top candidates" for a patch.
CANDIDATE_K = int(os.environ.get("SIE_FIXER_CANDIDATE_K", "6"))

DEFAULT_LLM_BASE_URL = "https://xavainf.com/v1"
DEFAULT_LLM_MODEL = "openai/gpt-5-nano"
LOCAL_SIE_URL = "http://127.0.0.1:8091"


def _float_env(name: str, default: str) -> float:
    return float(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    sie_mode: str
    llm_mode: str
    allow_fake: bool
    sie_base_url: str | None
    sie_api_key: str | None
    llm_base_url: str
    llm_api_key: str | None
    llm_model: str
    spend_cap_usd: float
    max_llm_calls: int
    input_usd_per_mtok: float
    output_usd_per_mtok: float
    max_completion_tokens: int
    connect_timeout_s: float
    read_timeout_s: float
    sample_dir: Path
    results_dir: Path

    @property
    def demo_evidence(self) -> bool:
        return self.sie_mode == "real" and self.llm_mode == "real" and not self.allow_fake


def load_settings(*, allow_fake: bool = False) -> Settings:
    sie_mode = os.environ.get("SIE_FIXER_SIE", "real").strip().lower()
    if sie_mode not in {"real", "fake"}:
        raise SystemExit(f"SIE_FIXER_SIE must be real or fake, got {sie_mode!r}")
    if sie_mode == "fake" and not allow_fake:
        raise SystemExit(
            "SIE_FIXER_SIE=fake is only for offline unit tests. "
            "Pass --allow-fake to acknowledge the run is not demo evidence."
        )
    if allow_fake:
        sie_mode = "fake"
    llm_mode = "fake" if sie_mode == "fake" else "real"
    base = os.environ.get("SIE_BASE_URL", "").strip() or None
    key = os.environ.get("SIE_API_KEY", "").strip() or None
    if sie_mode == "real" and base is None and key is None:
        base = LOCAL_SIE_URL
    llm_key = os.environ.get("LLM_API_KEY", "").strip() or os.environ.get("XAVA_API_KEY", "").strip() or None
    return Settings(
        sie_mode=sie_mode,
        llm_mode=llm_mode,
        allow_fake=allow_fake or sie_mode == "fake",
        sie_base_url=base,
        sie_api_key=key if base is None or _is_serverless(base) else None,
        llm_base_url=os.environ.get("LLM_BASE_URL", DEFAULT_LLM_BASE_URL).strip() or DEFAULT_LLM_BASE_URL,
        llm_api_key=llm_key,
        llm_model=os.environ.get("LLM_MODEL", DEFAULT_LLM_MODEL).strip() or DEFAULT_LLM_MODEL,
        spend_cap_usd=_float_env("SIE_FIXER_SPEND_CAP_USD", "1"),
        max_llm_calls=int(os.environ.get("SIE_FIXER_MAX_LLM_CALLS", "12")),
        input_usd_per_mtok=_float_env("LLM_INPUT_USD_PER_MTOK", "0.05"),
        output_usd_per_mtok=_float_env("LLM_OUTPUT_USD_PER_MTOK", "0.40"),
        max_completion_tokens=int(os.environ.get("SIE_FIXER_MAX_COMPLETION_TOKENS", "2500")),
        connect_timeout_s=_float_env("SIE_FIXER_CONNECT_TIMEOUT", "10"),
        read_timeout_s=_float_env("SIE_FIXER_READ_TIMEOUT", "300"),
        sample_dir=SAMPLE_DIR,
        results_dir=_results_dir(),
    )


def _results_dir() -> Path:
    raw = os.environ.get("SIE_FIXER_RESULTS_DIR", "").strip()
    if not raw:
        return RESULTS_DIR
    path = Path(raw)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def _is_serverless(base_url: str) -> bool:
    return "api.superlinked.com" in base_url
