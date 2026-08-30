"""hermes-signal-parser — parse Telegram trading-signal text+image via Hermes.

A deliberately small library/CLI that turns a signal message (caption text AND
the attached image) into a single, valid signal JSON. It relies entirely on a
running Hermes proxy (OpenAI-compatible) using the free vision model
`stepfun/step-3.7-flash:free` — no API key required.

Public API:
    from hermes_signal_parser import parse_signal
    sig = parse_signal(text="$WIF ...", image="chart.jpg")   # -> Signal dict
    parse_signal_file(text, image) -> Signal dict             # CLI entry
"""

from __future__ import annotations

from .core import (
    DEFAULT_MODEL,
    DEFAULT_PROXY_URL,
    HermesParser,
    parse_signal,
    parse_signal_file,
)
from .models import Signal, parse_llm_json

__all__ = [
    "Signal",
    "HermesParser",
    "parse_signal",
    "parse_signal_file",
    "parse_llm_json",
    "DEFAULT_MODEL",
    "DEFAULT_PROXY_URL",
]
