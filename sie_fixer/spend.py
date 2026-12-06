"""Hard cap on chat-completions spend. Rates are estimates used only for the cap."""

from __future__ import annotations

from dataclasses import dataclass, field


class SpendCapExceeded(RuntimeError):
    pass


@dataclass
class SpendLedger:
    cap_usd: float
    max_calls: int
    usd_per_input_token: float
    usd_per_output_token: float
    spent_usd: float = 0.0
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    notes: list[str] = field(default_factory=list)

    def authorize(self, estimated_input_tokens: int, max_output_tokens: int) -> None:
        if self.calls >= self.max_calls:
            raise SpendCapExceeded(f"LLM call cap of {self.max_calls} reached")
        estimated = (
            estimated_input_tokens * self.usd_per_input_token
            + max_output_tokens * self.usd_per_output_token
        )
        if self.spent_usd + estimated > self.cap_usd + 1e-12:
            raise SpendCapExceeded(
                f"estimated ${self.spent_usd + estimated:.4f} would pass the ${self.cap_usd:.2f} cap"
            )

    def commit(self, input_tokens: int, output_tokens: int) -> None:
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.spent_usd += input_tokens * self.usd_per_input_token + output_tokens * self.usd_per_output_token

    def as_dict(self) -> dict[str, object]:
        return {
            "cap_usd": self.cap_usd,
            "max_calls": self.max_calls,
            "spent_usd_estimated": round(self.spent_usd, 6),
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "notes": self.notes,
            "rates_are_estimates": True,
        }
