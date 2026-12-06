"""Load seeded failure cases. Gold locations are for scoring, not for the model."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sie_fixer.config import CASES_DIR


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    gold_id: str
    edits: tuple[dict[str, str], ...]
    plant: tuple[tuple[str, str], ...]
    group: str


def load_cases(cases_dir: Path | None = None) -> list[Case]:
    root = cases_dir or CASES_DIR
    cases: list[Case] = []
    for path in sorted(root.glob("*.json")):
        if path.name == "probes.json":
            continue
        raw = json.loads(path.read_text(encoding="utf-8"))
        plant = tuple((item["path"], item["content"]) for item in raw.get("plant") or [])
        edits = tuple(raw["edits"])
        cases.append(
            Case(
                id=raw["id"],
                title=raw["title"],
                gold_id=raw["gold_id"],
                edits=edits,
                plant=plant,
                group=raw.get("group", "repair"),
            )
        )
    return cases


def load_probes(cases_dir: Path | None = None) -> list[dict[str, str]]:
    path = (cases_dir or CASES_DIR) / "probes.json"
    return list(json.loads(path.read_text(encoding="utf-8")))
