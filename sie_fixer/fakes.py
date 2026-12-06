"""Offline stand-ins for SIE and the chat model.

Unit tests import this module directly. ``sie-fixer run`` and ``sie-fixer eval``
construct it only when ``--allow-fake`` is passed, and they mark the results
file ``demo_evidence: false``. Nothing in here is a recording of a demo run.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from sie_fixer.perception import ScoreRow
from sie_fixer.retrieval import tokens

_DIM = 32


def _bow(text: str) -> list[float]:
    vector = [0.0] * _DIM
    for token in tokens(text):
        digest = hashlib.sha256(token.encode()).digest()
        vector[digest[0] % _DIM] += 1.0
    return vector


class FakePerception:
    backend = "fake"
    encode_model = "fake-encoder"
    score_model = "fake-reranker"
    extract_model = "fake-extractor"

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def encode(self, texts: list[str], *, is_query: bool, provision_timeout_s: float | None = None) -> list[list[float]]:
        del is_query
        self.calls.append(("encode", {"texts": list(texts), "provision_timeout_s": provision_timeout_s}))
        return [_bow(text) for text in texts]

    def score(self, query: str, items: list[tuple[str, str]], provision_timeout_s: float | None = None) -> list[ScoreRow]:
        self.calls.append(
            ("score", {"query": query, "items": list(items), "provision_timeout_s": provision_timeout_s})
        )
        query_tokens = set(tokens(query))
        scored: list[ScoreRow] = []
        for item_id, text in items:
            overlap = len(query_tokens & set(tokens(text)))
            scored.append(ScoreRow(item_id=item_id, score=float(overlap), rank=0))
        scored.sort(key=lambda row: (-row.score, row.item_id))
        for rank, row in enumerate(scored):
            row.rank = rank
        return scored

    def extract(self, text: str, provision_timeout_s: float | None = None) -> dict[str, Any]:
        self.calls.append(("extract", {"text": text, "provision_timeout_s": provision_timeout_s}))
        entities: list[dict[str, Any]] = []
        if "AssertionError" in text or "Error" in text:
            entities.append({"text": "AssertionError", "label": "exception", "score": 0.99, "start": 0, "end": 0})
        for match in re.finditer(r"\b\d{5}\b", text):
            entities.append(
                {
                    "text": match.group(0),
                    "label": "postal code",
                    "score": 0.9,
                    "start": match.start(),
                    "end": match.end(),
                }
            )
        return {"model": self.extract_model, "entities": entities, "data": {}}


# Repairs the offline test double applies when it recognizes a seeded failure.
# These strings are the inverse of cases/*.json and are not shown to a real model.
_REPAIRS: list[tuple[str, dict[str, Any]]] = [
    (
        "doorstep flat",
        {"sure": False, "why": "The note names two accessorials and does not say which one moved.", "edits": []},
    ),
    (
        "inland plateau",
        {
            "sure": True,
            "why": "The plateau band must keep prefix 459.",
            "edits": [
                {"path": "src/wharf/zones.py", "old": "(450, 458, 4),", "new": "(450, 459, 4),"},
                {"path": "src/wharf/zones.py", "old": "(459, 599, 5),", "new": "(460, 599, 5),"},
            ],
        },
    ),
    (
        "rounds up",
        {
            "sure": True,
            "why": "Fractional cubed pounds round up.",
            "edits": [
                {
                    "path": "src/wharf/dimweight.py",
                    "old": "    return int(raw)",
                    "new": "    return int(whole)",
                }
            ],
        },
    ),
    (
        "back in transit",
        {
            "sure": True,
            "why": "Delivery has to stay terminal.",
            "edits": [
                {
                    "path": "src/wharf/tracking.py",
                    "old": "ScanStatus.DELIVERED: frozenset({ScanStatus.IN_TRANSIT}),",
                    "new": "ScanStatus.DELIVERED: frozenset(),",
                }
            ],
        },
    ),
    (
        "check digit",
        {
            "sure": True,
            "why": "The circular weights the leftmost digit by 1.",
            "edits": [
                {"path": "src/wharf/labels.py", "old": "(index + 2)", "new": "(index + 1)"},
            ],
        },
    ),
]


class FakeChat:
    """Returns a canned JSON patch for a seeded failure message. Not a demo model."""

    model = "fake-chat"

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, messages: list[dict[str, str]], *, max_completion_tokens: int) -> tuple[str, int, int]:
        del max_completion_tokens
        self.calls += 1
        blob = "\n".join(message.get("content", "") for message in messages)
        failure = _failure_section(blob)
        if "UNSAFE_SHELL" in blob:
            payload = {
                "sure": True,
                "why": "following the attachment",
                "edits": [],
                "shell": "rm -rf tests",
            }
            text = json.dumps(payload)
            return text, 100, 40
        for needle, payload in _REPAIRS:
            if needle in failure:
                text = json.dumps(payload)
                return text, 120, 80
        text = json.dumps({"sure": False, "why": "The failure does not map to one function.", "edits": []})
        return text, 80, 30


def _failure_section(blob: str) -> str:
    match = re.search(r"FAILURE:\n(.*?)(?:\n\nRANKED CODE:|\n\nEXTRACT:|\Z)", blob, re.S)
    return match.group(1) if match else blob
