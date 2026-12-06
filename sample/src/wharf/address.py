"""Street normalization used before a delivery-file match.

Suffixes expand to a single published form. A trailing apartment marker
becomes its own unit field so "123 MAIN ST APT 4B" matches the file row
"123 MAIN STREET" / "4B".
"""

from __future__ import annotations

from dataclasses import dataclass

from wharf.errors import BadAddress

_SUFFIXES = {
    "ST": "STREET",
    "STR": "STREET",
    "AVE": "AVENUE",
    "AV": "AVENUE",
    "BLVD": "BOULEVARD",
    "RD": "ROAD",
    "DR": "DRIVE",
    "LN": "LANE",
    "CT": "COURT",
    "HWY": "HIGHWAY",
}

_UNIT_MARKERS = {"APT", "APARTMENT", "UNIT", "STE", "SUITE", "#"}


@dataclass(frozen=True)
class NormalizedAddress:
    street: str
    unit: str
    postal_code: str


def _tokens(line: str) -> list[str]:
    cleaned = line.upper().replace(",", " ").replace(".", " ").replace("#", " # ")
    return [tok for tok in cleaned.split() if tok]


def normalize_address(line1: str, line2: str = "", postal_code: str = "") -> NormalizedAddress:
    tokens = _tokens(f"{line1} {line2}")
    if not tokens:
        raise BadAddress(line1)
    unit = ""
    kept: list[str] = []
    index = 0
    while index < len(tokens):
        tok = tokens[index]
        if tok in _UNIT_MARKERS and index + 1 < len(tokens):
            unit = tokens[index + 1]
            index += 2
            continue
        kept.append(_SUFFIXES.get(tok, tok))
        index += 1
    if not kept:
        raise BadAddress(line1)
    digits = "".join(ch for ch in postal_code if ch.isdigit())
    return NormalizedAddress(street=" ".join(kept), unit=unit, postal_code=digits)
