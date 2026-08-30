"""Signal data model + robust LLM-JSON parsing."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Signal:
    """Structured trading signal. Every field is nullable; `valid` gates downstream.

    `valid=True` means the LLM returned a recognizable trade idea (pair + a
    direction or at least one price level). `valid=False` (e.g. pure commentary)
    should be skipped by the next step.
    """

    pair: str | None = None
    direction: str | None = None          # LONG | SHORT | None
    entry: float | None = None
    stop_loss: float | None = None
    take_profits: list[float] = field(default_factory=list)
    leverage: int | None = None
    quantity: float | None = None
    order_type: str | None = None        # MARKET | LIMIT
    kind: str = "UNKNOWN"                 # SIGNAL | MANAGEMENT | UNKNOWN
    mgmt_action: str | None = None       # TP1_PARTIAL | FULL_CLOSE | SL_TO_ENTRY | TP_MOVE | CLOSE_TRIGGER
    confidence: float | None = None      # 0..1, LLM self-report
    valid: bool = False
    raw_text: str | None = None          # original caption (echoed for traceability)
    notes: str | None = None             # LLM free-text rationale / caveats

    def to_json(self, *, indent: int | None = 2) -> str:
        return json.dumps(asdict(self), indent=indent, ensure_ascii=False)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_llm_json(content: str) -> dict[str, Any]:
    """Extract a JSON object from an LLM response that may wrap it in prose/code fences.

    Handles: ```json ... ```, leading/trailing text, and BOM. Raises ValueError
    if no JSON object can be found.
    """
    if not content:
        raise ValueError("empty LLM content")
    text = content.strip()
    # Strip a single markdown code fence if present.
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    # Find the first balanced-ish {...} block.
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("no JSON object found in LLM response")
    blob = text[start : end + 1]
    try:
        return json.loads(blob)
    except json.JSONDecodeError as e:
        raise ValueError(f"invalid JSON from LLM: {e}") from e
