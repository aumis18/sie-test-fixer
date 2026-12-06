"""Rank function chunks: no-retrieval, keyword overlap, SIE encode, SIE rerank."""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from sie_fixer.chunking import Chunk
from sie_fixer.perception import Perception, PerceptionError, ScoreRow

_STOP = frozenset(
    "a an the of to and or for on in was were is are be this that with from by at it its into than then not".split()
)
_TOKEN = re.compile(r"[a-z0-9]+")
ENCODE_POOL = 20


def tokens(text: str) -> list[str]:
    return [tok for tok in _TOKEN.findall(text.lower()) if tok not in _STOP and len(tok) > 1]


@dataclass
class Ranked:
    method: str
    ids: list[str]
    scores: list[float]


@dataclass
class Retrieval:
    query: str
    encode: Ranked
    rerank: Ranked
    keyword: Ranked
    no_retrieval: Ranked
    rerank_ok: bool
    rerank_error: str | None
    encode_model: str
    score_model: str


def no_retrieval_rank(query: str, chunks: list[Chunk]) -> Ranked:
    """Locations whose function name or file name is written in the failure text."""
    ids: list[str] = []
    for chunk in chunks:
        name = chunk.qualname.split(".")[-1]
        file_name = chunk.path.rsplit("/", 1)[-1]
        if re.search(rf"\b{re.escape(name)}\b", query) or file_name in query:
            ids.append(chunk.id)
    return Ranked("no-retrieval", ids, [1.0] * len(ids))


def keyword_rank(query: str, chunks: list[Chunk]) -> Ranked:
    query_tokens = tokens(query)
    if not query_tokens:
        return Ranked("keyword", [chunk.id for chunk in chunks], [0.0] * len(chunks))
    query_set = set(query_tokens)
    scored: list[tuple[str, float]] = []
    for chunk in chunks:
        chunk_tokens = set(tokens(chunk.text))
        overlap = len(query_set & chunk_tokens) / len(query_set)
        scored.append((chunk.id, overlap))
    scored.sort(key=lambda item: (-item[1], item[0]))
    return Ranked("keyword", [item[0] for item in scored], [item[1] for item in scored])


def _cosine_matrix(query: np.ndarray, docs: np.ndarray) -> np.ndarray:
    query_norm = np.linalg.norm(query)
    doc_norms = np.linalg.norm(docs, axis=1)
    denom = doc_norms * query_norm
    dots = docs @ query
    with np.errstate(divide="ignore", invalid="ignore"):
        sims = np.divide(dots, denom, out=np.zeros_like(dots), where=denom > 0)
    return sims


def sie_rank(query: str, chunks: list[Chunk], perception: Perception) -> tuple[Ranked, Ranked, bool, str | None]:
    if not chunks:
        empty = Ranked("sie-encode", [], [])
        return empty, Ranked("sie-rerank", [], []), False, "no chunks"
    doc_vectors = perception.encode([chunk.text for chunk in chunks], is_query=False)
    query_vector = perception.encode([query], is_query=True)[0]
    docs = np.asarray(doc_vectors, dtype=np.float32)
    query_arr = np.asarray(query_vector, dtype=np.float32)
    sims = _cosine_matrix(query_arr, docs)
    order = np.argsort(-sims, kind="mergesort")
    encode = Ranked(
        "sie-encode",
        [chunks[int(index)].id for index in order],
        [float(sims[int(index)]) for index in order],
    )
    pool = [chunks[int(index)] for index in order[:ENCODE_POOL]]
    try:
        scored = perception.score(query, [(chunk.id, chunk.text) for chunk in pool])
    except PerceptionError as exc:
        return encode, Ranked("sie-rerank", list(encode.ids), list(encode.scores)), False, str(exc)
    reranked = _merge_scores(pool, scored, encode)
    return encode, reranked, True, None


def _merge_scores(pool: list[Chunk], scored: list[ScoreRow], encode: Ranked) -> Ranked:
    by_id = {row.item_id: row for row in scored}
    ordered = sorted(pool, key=lambda chunk: (by_id[chunk.id].rank if chunk.id in by_id else 10_000, chunk.id))
    # If the server omitted ids, fall back to the returned order.
    if scored and all(not row.item_id or row.item_id.startswith("item-") for row in scored):
        ordered = []
        pool_by_index = {f"item-{index}": chunk for index, chunk in enumerate(pool)}
        for row in sorted(scored, key=lambda item: item.rank):
            chunk = pool_by_index.get(row.item_id)
            if chunk is not None:
                ordered.append(chunk)
    ids = [chunk.id for chunk in ordered]
    scores = [by_id[chunk.id].score if chunk.id in by_id else 0.0 for chunk in ordered]
    seen = set(ids)
    for chunk_id, score in zip(encode.ids, encode.scores):
        if chunk_id not in seen:
            ids.append(chunk_id)
            scores.append(score)
    return Ranked("sie-rerank", ids, scores)


def retrieve_many(queries: list[str], chunks: list[Chunk], perception: Perception) -> list[Retrieval]:
    """Encode the corpus once, then encode and score each query."""
    if not chunks:
        return [retrieve(query, chunks, perception) for query in queries]
    doc_vectors = perception.encode([chunk.text for chunk in chunks], is_query=False)
    docs = np.asarray(doc_vectors, dtype=np.float32)
    results: list[Retrieval] = []
    for query in queries:
        query_vector = perception.encode([query], is_query=True)[0]
        sims = _cosine_matrix(np.asarray(query_vector, dtype=np.float32), docs)
        order = np.argsort(-sims, kind="mergesort")
        encode = Ranked(
            "sie-encode",
            [chunks[int(index)].id for index in order],
            [float(sims[int(index)]) for index in order],
        )
        pool = [chunks[int(index)] for index in order[:ENCODE_POOL]]
        rerank_ok = True
        rerank_error = None
        try:
            scored = perception.score(query, [(chunk.id, chunk.text) for chunk in pool])
            rerank = _merge_scores(pool, scored, encode)
        except PerceptionError as exc:
            rerank_ok = False
            rerank_error = str(exc)
            rerank = Ranked("sie-rerank", list(encode.ids), list(encode.scores))
        results.append(
            Retrieval(
                query=query,
                encode=encode,
                rerank=rerank,
                keyword=keyword_rank(query, chunks),
                no_retrieval=no_retrieval_rank(query, chunks),
                rerank_ok=rerank_ok,
                rerank_error=rerank_error,
                encode_model=perception.encode_model,
                score_model=perception.score_model,
            )
        )
    return results


def retrieve(query: str, chunks: list[Chunk], perception: Perception) -> Retrieval:
    encode, rerank, ok, error = sie_rank(query, chunks, perception)
    return Retrieval(
        query=query,
        encode=encode,
        rerank=rerank,
        keyword=keyword_rank(query, chunks),
        no_retrieval=no_retrieval_rank(query, chunks),
        rerank_ok=ok,
        rerank_error=error,
        encode_model=perception.encode_model,
        score_model=perception.score_model,
    )


def hit_at(ids: list[str], gold_id: str, k: int) -> bool:
    return gold_id in ids[:k]


def margin(rerank: Ranked) -> float | None:
    if len(rerank.scores) < 2:
        return None
    return float(rerank.scores[0] - rerank.scores[1])
