"""One tiny call per configured SIE model so the first real request is warm.

This module does not import the chat client.
"""

from __future__ import annotations

import time
from typing import Any

# sie-sdk waits this long for Serverless capacity on a cold model.
DEFAULT_PROVISION_TIMEOUT_S = 900.0


def warmup(perception: Any, *, provision_timeout_s: float = DEFAULT_PROVISION_TIMEOUT_S) -> list[dict[str, Any]]:
    """Call encode, score, and extract once each. Return per-model latency rows."""
    rows: list[dict[str, Any]] = []
    started = time.perf_counter()
    perception.encode(["warm up"], is_query=True, provision_timeout_s=provision_timeout_s)
    rows.append(_row("encode", perception.encode_model, time.perf_counter() - started))

    started = time.perf_counter()
    perception.score("warm up", [("warm-up", "warm up")], provision_timeout_s=provision_timeout_s)
    rows.append(_row("score", perception.score_model, time.perf_counter() - started))

    started = time.perf_counter()
    perception.extract("Warm up the extractor.", provision_timeout_s=provision_timeout_s)
    rows.append(_row("extract", perception.extract_model, time.perf_counter() - started))
    return rows


def _row(call: str, model: str, seconds: float) -> dict[str, Any]:
    return {"call": call, "model": model, "seconds": round(seconds, 3)}


def main(argv: list[str] | None = None) -> int:
    """CLI entry used by ``python -m sie_fixer warmup``. Does not import sie_fixer.cli."""
    import argparse
    import os

    from sie_fixer.config import load_settings
    from sie_fixer.perception import PerceptionError, build_perception
    from sie_fixer.redact import redact

    parser = argparse.ArgumentParser(prog="sie_fixer warmup")
    parser.add_argument("--allow-fake", action="store_true")
    args = parser.parse_args(argv)
    try:
        settings = load_settings(allow_fake=args.allow_fake)
    except SystemExit as exc:
        print(exc, file=__import__("sys").stderr)
        return 2
    timeout = float(os.environ.get("SIE_FIXER_PROVISION_TIMEOUT_S", str(DEFAULT_PROVISION_TIMEOUT_S)))
    perception = build_perception(settings)
    try:
        rows = warmup(perception, provision_timeout_s=timeout)
    except PerceptionError as exc:
        print(redact(str(exc)), file=__import__("sys").stderr)
        return 2
    finally:
        close = getattr(perception, "close", None)
        if close:
            close()
    resolved = getattr(perception, "resolved_base_url", None) or settings.sie_base_url or "https://api.superlinked.com"
    print(f"backend: {perception.backend}")
    print(f"base_url: {resolved}")
    print(f"provision_timeout_s: {timeout:.0f}")
    for row in rows:
        print(f"{row['call']}: {row['model']} {row['seconds']:.3f}s")
    return 0
