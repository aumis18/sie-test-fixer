"""Refuse a patch when retrieval is unusable or the edit leaves the shortlist.

Qwen3-Reranker scores on Serverless sit near 1.0, so the gap between rank 0
and rank 1 is often under 0.002 even when rank 0 is the right function.
ms-marco MiniLM logits are spread out, and a 0.05 gap is a real near-tie.
The absolute floor is therefore per model. An exact tie still abstains.
A proposed edit whose file is outside the top candidates is refused on every
backend. That is what stops a patch of a function the reranker left at rank 10.
"""

from __future__ import annotations

# Logit cross-encoders. A gap under this is a near-tie on that scale.
_MINILM_MARGIN = 0.05


def resolve_margin_floor(score_model: str | None, explicit: float | None) -> float:
    """Return the absolute gap that counts as 'too close to patch'.

    ``explicit`` is ``SIE_FIXER_ABSTAIN_MARGIN`` when the operator set it.
    Otherwise MiniLM-class logit rerankers use 0.05 and saturated
    probability rerankers (Qwen3-Reranker) use 0, so a 0.001 gap does not
    abstain. 0 disables the absolute gate. Exact ties are handled separately.
    """
    if explicit is not None:
        return explicit
    name = score_model or ""
    if "MiniLM" in name or "ms-marco" in name:
        return _MINILM_MARGIN
    return 0.0


def dedupe_ranked(chunk_ids: list[str], scores: list[float]) -> tuple[list[str], list[float]]:
    """Keep the first (highest) score for each function id."""
    seen: set[str] = set()
    ids: list[str] = []
    kept: list[float] = []
    for chunk_id, score in zip(chunk_ids, scores):
        if chunk_id in seen:
            continue
        seen.add(chunk_id)
        ids.append(chunk_id)
        kept.append(float(score))
    return ids, kept


def abstain_reason(
    *,
    scores: list[float],
    chunk_ids: list[str],
    edits: list[dict] | None = None,
    margin_floor: float | None = None,
    top_score_floor: float | None = None,
    candidate_k: int = 6,
    score_model: str | None = None,
    chunk_texts: dict[str, str] | None = None,
    check_scores: bool = True,
) -> str | None:
    """Return a sentence when the agent should stay unsure, else None."""
    ids, ranked = dedupe_ranked(chunk_ids, scores)
    if check_scores:
        if not ranked:
            return "Retrieval returned no scores. Not patching."
        top = ranked[0]
        if top_score_floor is not None and top < top_score_floor:
            return f"Top rerank score {top:.3f} is below {top_score_floor}. Not patching."
        if len(ranked) >= 2:
            gap = ranked[0] - ranked[1]
            floor = resolve_margin_floor(score_model, margin_floor)
            if gap <= 1e-9:
                return f"Top two locations tie (margin {gap:.3f}). Not patching."
            if floor > 0 and gap < floor:
                return (
                    f"Top two locations differ by {gap:.3f}, under the {floor} margin. "
                    "Not patching."
                )
    outside = edits_outside_candidates(edits or [], ids, candidate_k, chunk_texts)
    if outside:
        listed = ", ".join(outside)
        return (
            f"Patch touches files outside the top retrieved candidates: {listed}. "
            "Not patching."
        )
    return None


def edits_outside_candidates(
    edits: list[dict],
    chunk_ids: list[str],
    candidate_k: int,
    chunk_texts: dict[str, str] | None = None,
) -> list[str]:
    """Files that are not among the top retrieved candidates.

    ``chunk_texts`` is accepted so callers can pass the shortlist bodies.
    A snippet that misses inside an allowed file is not a shortlist failure.
    That case is a zero-copy apply, which may be retried once.
    """
    del chunk_texts
    allowed = {chunk_id.split("::", 1)[0] for chunk_id in chunk_ids[:candidate_k]}
    outside: list[str] = []
    for edit in edits:
        path = str(edit.get("path", ""))
        if path and path not in allowed and path not in outside:
            outside.append(path)
    return outside
