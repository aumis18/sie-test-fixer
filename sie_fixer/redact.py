"""Strip credential-shaped text before it reaches a log or a results file."""

from __future__ import annotations

import os
import re

_SECRET_ENVS = ("SIE_API_KEY", "XAVA_API_KEY", "LLM_API_KEY", "OPENAI_API_KEY")
_KEY_RE = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")
# Do not eat trailing quotes; otherwise results JSON like
# {"auth": "Authorization: Bearer"} becomes invalid after the EXIT redaction pass.
_AUTH_RE = re.compile(r'(?i)((?:api[_-]?key|authorization|bearer)\s*[:=]\s*)[^\s"\']+')


def redact(text: str) -> str:
    out = text
    for name in _SECRET_ENVS:
        value = os.environ.get(name) or ""
        if len(value) >= 6:
            out = out.replace(value, f"[redacted:{name}]")
    out = _KEY_RE.sub("[redacted:key]", out)
    out = _AUTH_RE.sub(r"\1[redacted]", out)
    return out
