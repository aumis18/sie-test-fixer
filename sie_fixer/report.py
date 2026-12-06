"""Shared result records: hit@k, slimming, and JSON writing."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sie_fixer.retrieval import Retrieval, hit_at


def score_methods(retrieval: Retrieval, gold_id: str) -> dict[str, Any]:
    methods = {
        "no_retrieval": retrieval.no_retrieval,
        "keyword": retrieval.keyword,
        "sie_encode": retrieval.encode,
        "sie_rerank": retrieval.rerank,
    }
    packed: dict[str, Any] = {}
    for name, ranked in methods.items():
        try:
            rank = ranked.ids.index(gold_id) + 1
        except ValueError:
            rank = None
        packed[name] = {
            "rank": rank,
            "hit_at_1": hit_at(ranked.ids, gold_id, 1),
            "hit_at_5": hit_at(ranked.ids, gold_id, 5),
            "top": [
                {"id": chunk_id, "score": round(score, 4)}
                for chunk_id, score in list(zip(ranked.ids, ranked.scores))[:5]
            ],
        }
    return packed


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    methods = ("no_retrieval", "keyword", "sie_encode", "sie_rerank")
    summary: dict[str, Any] = {"n": len(rows)}
    for method in methods:
        hit1 = sum(1 for row in rows if row["methods"][method]["hit_at_1"])
        hit5 = sum(1 for row in rows if row["methods"][method]["hit_at_5"])
        summary[method] = {
            "hit_at_1": _rate(hit1, len(rows)),
            "hit_at_5": _rate(hit5, len(rows)),
            "hits_at_1": hit1,
            "hits_at_5": hit5,
        }
    return summary


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def slim_case(report: dict[str, Any]) -> dict[str, Any]:
    retrieval = report.get("retrieval")
    if isinstance(retrieval, dict):
        for key in ("sie_encode", "sie_rerank", "keyword", "no_retrieval"):
            packed = retrieval.get(key)
            if isinstance(packed, dict):
                packed.pop("full_ids", None)
    return report


def _rate(hits: int, n: int) -> float | None:
    if n == 0:
        return None
    return round(hits / n, 4)
