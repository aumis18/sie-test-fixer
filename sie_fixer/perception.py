"""Real Superlinked SIE calls: encode, score, and extract.

Fake clients live in ``sie_fixer.fakes`` and are not constructed here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from sie_fixer.config import ENCODE_MODEL, EXTRACT_LABELS, EXTRACT_MODEL, SCORE_MODEL, Settings
from sie_fixer.redact import redact


class PerceptionError(RuntimeError):
    pass


@dataclass
class ScoreRow:
    item_id: str
    score: float
    rank: int


class Perception(Protocol):
    backend: str
    encode_model: str
    score_model: str
    extract_model: str

    def encode(self, texts: list[str], *, is_query: bool) -> list[list[float]]: ...

    def score(self, query: str, items: list[tuple[str, str]]) -> list[ScoreRow]: ...

    def extract(self, text: str) -> dict[str, Any]: ...


@dataclass
class RealPerception:
    """Talks to SIE Serverless or a self-hosted sie-server. No recorded responses."""

    base_url: str | None
    api_key: str | None
    connect_timeout_s: float
    read_timeout_s: float
    encode_model: str = ENCODE_MODEL
    score_model: str = SCORE_MODEL
    extract_model: str = EXTRACT_MODEL
    backend: str = "sie"
    observed_models: dict[str, str] = field(default_factory=dict)
    served_by: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        from sie_sdk import SIEClient

        kwargs: dict[str, Any] = {
            "connect_timeout_s": self.connect_timeout_s,
            "read_timeout_s": self.read_timeout_s,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        # Omitting base_url is the Serverless path. sie-sdk then uses
        # https://api.superlinked.com and sends Authorization: Bearer <SIE_API_KEY>.
        if self.base_url:
            self._client = SIEClient(self.base_url, **kwargs)
            host = self.base_url
            self.backend = "sie-server" if "localhost" in host or "127.0.0.1" in host else "sie-remote"
        else:
            self._client = SIEClient(**kwargs)
            self.backend = "sie-serverless"
        self.resolved_base_url = str(self._client.base_url)

    def close(self) -> None:
        close = getattr(self._client, "close", None)
        if close:
            close()

    def encode(self, texts: list[str], *, is_query: bool, provision_timeout_s: float | None = None) -> list[list[float]]:
        if not texts:
            return []
        from sie_sdk.types import Item

        items = [Item(id=f"t{i}", text=text) for i, text in enumerate(texts)]
        try:
            result = self._client.encode(
                self.encode_model,
                items,
                is_query=is_query,
                provision_timeout_s=provision_timeout_s,
            )
        except Exception as exc:  # SDK raises its own hierarchy; keep the message redacted.
            raise PerceptionError(redact(str(exc))) from exc
        rows = result if isinstance(result, list) else [result]
        vectors: list[list[float]] = []
        for row in rows:
            self._note("encode", row)
            dense = row["dense"]
            vectors.append([float(value) for value in dense])
        if len(vectors) != len(texts):
            raise PerceptionError(f"encode returned {len(vectors)} vectors for {len(texts)} texts")
        return vectors

    def score(
        self,
        query: str,
        items: list[tuple[str, str]],
        provision_timeout_s: float | None = None,
    ) -> list[ScoreRow]:
        if not items:
            return []
        from sie_sdk.types import Item

        try:
            result = self._client.score(
                self.score_model,
                Item(id="query", text=query),
                [Item(id=item_id, text=text) for item_id, text in items],
                provision_timeout_s=provision_timeout_s,
            )
        except Exception as exc:
            raise PerceptionError(redact(str(exc))) from exc
        self._note("score", result)
        rows: list[ScoreRow] = []
        for entry in result["scores"]:
            rows.append(
                ScoreRow(
                    item_id=str(entry.get("item_id") or ""),
                    score=float(entry["score"]),
                    rank=int(entry["rank"]),
                )
            )
        return rows

    def extract(self, text: str, provision_timeout_s: float | None = None) -> dict[str, Any]:
        from sie_sdk.types import Item

        try:
            result = self._client.extract(
                self.extract_model,
                Item(id="failure", text=text[:2000]),
                labels=list(EXTRACT_LABELS),
                provision_timeout_s=provision_timeout_s,
            )
        except Exception as exc:
            raise PerceptionError(redact(str(exc))) from exc
        self._note("extract", result)
        entities = []
        for entity in result.get("entities") or []:
            entities.append(
                {
                    "text": entity.get("text"),
                    "label": entity.get("label"),
                    "score": entity.get("score"),
                    "start": entity.get("start"),
                    "end": entity.get("end"),
                }
            )
        return {
            "model": result.get("model") or self.extract_model,
            "entities": entities,
            "data": result.get("data") or {},
        }

    def _note(self, kind: str, row: Any) -> None:
        model = None
        if isinstance(row, dict):
            model = row.get("model")
            request = row.get("request") or {}
            served = request.get("served_by") if isinstance(request, dict) else None
            if served:
                self.served_by.append(str(served))
        elif isinstance(row, list) and row and isinstance(row[0], dict):
            model = row[0].get("model")
        if model:
            self.observed_models[kind] = str(model)


def build_perception(settings: Settings) -> Perception:
    if settings.sie_mode == "fake":
        if not settings.allow_fake:
            raise PerceptionError("fake SIE was requested without --allow-fake")
        from sie_fixer.fakes import FakePerception

        return FakePerception()
    return RealPerception(
        base_url=settings.sie_base_url,
        api_key=settings.sie_api_key,
        connect_timeout_s=settings.connect_timeout_s,
        read_timeout_s=settings.read_timeout_s,
    )
