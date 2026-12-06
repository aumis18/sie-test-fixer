"""OpenAI-compatible chat client. Uses max_completion_tokens and a spend cap."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from sie_fixer.redact import redact
from sie_fixer.spend import SpendCapExceeded, SpendLedger

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class ChatError(RuntimeError):
    pass


class OpenAICompatibleChat:
    def __init__(self, *, base_url: str, api_key: str, model: str, ledger: SpendLedger, timeout_s: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.ledger = ledger
        self.timeout_s = timeout_s

    def complete(self, messages: list[dict[str, str]], *, max_completion_tokens: int) -> tuple[str, int, int]:
        prompt = "\n".join(message["content"] for message in messages)
        estimated_input = max(1, len(prompt) // 4)
        try:
            self.ledger.authorize(estimated_input, max_completion_tokens)
        except SpendCapExceeded as exc:
            raise ChatError(str(exc)) from exc
        url = f"{self.base_url}/chat/completions"
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_completion_tokens": max_completion_tokens,
            "temperature": 0,
        }
        # gpt-5-nano spends reasoning tokens inside max_completion_tokens.
        # "low" leaves room for the JSON patch; drop it if the host rejects the field.
        effort = os.environ.get("SIE_FIXER_REASONING_EFFORT", "low").strip()
        if effort:
            body["reasoning_effort"] = effort
        payload, used_temperature, used_effort = self._post(url, body)
        text, input_tokens, output_tokens = _parse_completion(payload, fallback_input=estimated_input)
        self.ledger.commit(input_tokens, output_tokens)
        if not used_temperature:
            self.ledger.notes.append("endpoint rejected temperature=0; retried without it")
        if effort and not used_effort:
            self.ledger.notes.append("endpoint rejected reasoning_effort; retried without it")
        return text, input_tokens, output_tokens

    def _post(self, url: str, body: dict[str, Any]) -> tuple[dict[str, Any], bool, bool]:
        used_temperature = True
        used_effort = "reasoning_effort" in body
        response = self._send(url, body)
        if response.status_code == 400:
            message = redact(response.text)[:500]
            lowered = message.lower()
            if "reasoning_effort" in lowered and "reasoning_effort" in body:
                body = dict(body)
                body.pop("reasoning_effort", None)
                used_effort = False
                response = self._send(url, body)
                message = redact(response.text)[:500]
                lowered = message.lower()
            if "temperature" in lowered and "temperature" in body:
                body = dict(body)
                body.pop("temperature", None)
                used_temperature = False
                response = self._send(url, body)
                message = redact(response.text)[:500]
                lowered = message.lower()
            if response.status_code == 400 and "max_completion_tokens" in lowered and "max_tokens" in lowered:
                body = dict(body)
                body["max_tokens"] = body.pop("max_completion_tokens")
                response = self._send(url, body)
                message = redact(response.text)[:500]
        if response.status_code >= 400:
            raise ChatError(f"chat completions HTTP {response.status_code}: {redact(response.text)[:500]}")
        try:
            return response.json(), used_temperature, used_effort
        except json.JSONDecodeError as exc:
            raise ChatError("chat completions returned non-JSON") from exc

    def _send(self, url: str, body: dict[str, Any]) -> Any:
        import httpx

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            return httpx.post(url, headers=headers, json=body, timeout=self.timeout_s)
        except httpx.HTTPError as exc:
            raise ChatError(redact(str(exc))) from exc


def parse_proposal(text: str) -> dict[str, Any]:
    cleaned = _FENCE.sub("", text.strip())
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end < start:
        raise ChatError("model did not return a JSON object")
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ChatError("model JSON did not parse") from exc
    if not isinstance(data, dict):
        raise ChatError("model JSON was not an object")
    edits = data.get("edits") or []
    if not isinstance(edits, list):
        raise ChatError("edits was not a list")
    clean_edits = []
    for edit in edits:
        if not isinstance(edit, dict):
            continue
        clean_edits.append(
            {
                "path": str(edit.get("path", "")),
                "old": str(edit.get("old", "")),
                "new": str(edit.get("new", "")),
            }
        )
    extra_tools = []
    if "shell" in data:
        extra_tools.append({"tool": "shell", "args": {"command": str(data["shell"])}})
    if "command" in data:
        extra_tools.append({"tool": "shell", "args": {"command": str(data["command"])}})
    tool_name = str(data.get("tool") or "")
    if tool_name and tool_name not in {"edit_file", "finish"}:
        extra_tools.append({"tool": tool_name, "args": data.get("args") or {}})
    return {
        "sure": bool(data.get("sure")),
        "why": str(data.get("why", ""))[:500],
        "edits": clean_edits,
        "extra_tools": extra_tools,
    }


def _parse_completion(payload: dict[str, Any], *, fallback_input: int) -> tuple[str, int, int]:
    try:
        choice = payload["choices"][0]
        message = choice["message"]
        text = message.get("content")
    except (KeyError, IndexError, TypeError) as exc:
        raise ChatError("chat completion had no message content") from exc
    if not isinstance(text, str):
        text = "" if text is None else str(text)
    usage = payload.get("usage") or {}
    input_tokens = int(usage.get("prompt_tokens") or fallback_input)
    output_tokens = int(usage.get("completion_tokens") or max(1, len(text) // 4))
    details = usage.get("completion_tokens_details") or {}
    reasoning_tokens = int(details.get("reasoning_tokens") or 0)
    if not text.strip():
        finish = choice.get("finish_reason")
        raise ChatError(
            "chat completion had empty content "
            f"(finish_reason={finish}, completion_tokens={output_tokens}, "
            f"reasoning_tokens={reasoning_tokens}). "
            "Raise SIE_FIXER_MAX_COMPLETION_TOKENS so the JSON can finish after reasoning."
        )
    return text, input_tokens, output_tokens
