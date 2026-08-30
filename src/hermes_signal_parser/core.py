"""Core: call the Hermes proxy (OpenAI-compatible) and shape the result."""

from __future__ import annotations

import base64
import os
from typing import Any

import httpx

from .models import Signal, parse_llm_json

DEFAULT_PROXY_URL = "http://localhost:8645/v1/chat/completions"
DEFAULT_MODEL = "stepfun/step-3.7-flash:free"

_SYSTEM_PROMPT = """You are a precision trading-signal extractor for crypto futures (Binance USDⓈ-M).
Given a Telegram message (caption text and, optionally, a chart image), extract the
trader's INTENT into strict JSON. Rules:
- pair: the ticker as a Binance futures symbol, e.g. WIF->"WIFUSDT", BONK->"1000BONKUSDT",
   BTC->"BTCUSDT". Output the *symbol*, not the bare ticker. If unknown, null.
- direction: "LONG" | "SHORT" | null. Only set when it is an actual entry call.
- entry: numeric entry price (float) or null. stop_loss / take_profits (array of floats).
- leverage (int), quantity (float), order_type ("MARKET"|"LIMIT"), confidence (0..1 float).
- kind: "SIGNAL" for a fresh entry idea, "MANAGEMENT" for a position action
  (tp1 booked, sl to entry, full close, tp move), "UNKNOWN" for pure commentary.
- mgmt_action: one of TP1_PARTIAL | FULL_CLOSE | SL_TO_ENTRY | TP_MOVE | CLOSE_TRIGGER
  when kind=MANAGEMENT, else null.
- valid: true ONLY if this is a real, actionable trade idea or management command
  (pair present AND (direction present OR at least one price level present));
  false for commentary / questions / memes.
- notes: one short sentence of caveats (e.g. "levels read from chart image"), else null.
READ THE CHART IMAGE for ENTRY/SL/TP when present — typed caption may omit them.
Output ONLY the JSON object, no prose, no code fence."""


def _b64_image(path_or_bytes: str | bytes) -> tuple[str, str]:
    """Return (mime, base64) for an image path or raw bytes."""
    if isinstance(path_or_bytes, bytes):
        data = path_or_bytes
        mime = "image/jpeg"
    else:
        with open(path_or_bytes, "rb") as fh:
            data = fh.read()
        ext = os.path.splitext(path_or_bytes)[1].lower()
        mime = {
            ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".webp": "image/webp", ".gif": "image/gif",
        }.get(ext, "image/jpeg")
    return mime, base64.b64encode(data).decode("ascii")


def _coerce(data: dict[str, Any], raw_text: str | None) -> Signal:
    """Turn raw LLM dict into a validated Signal (typed, null-safe)."""
    def num(v):
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    def to_float_list(v):
        if v is None:
            return []
        if isinstance(v, (int, float)):
            return [float(v)]
        if isinstance(v, str):
            v = v.strip()
            if not v:
                return []
            try:
                return [float(x) for x in v.replace(";", ",").split(",") if x.strip()]
            except ValueError:
                return []
        if isinstance(v, list):
            out = []
            for x in v:
                n = num(x)
                if n is not None:
                    out.append(n)
            return out
        return []

    direction = (data.get("direction") or None)
    if isinstance(direction, str):
        direction = direction.upper()
        direction = direction if direction in ("LONG", "SHORT") else None

    kind = (data.get("kind") or "UNKNOWN")
    if isinstance(kind, str):
        kind = kind.upper()
        kind = kind if kind in ("SIGNAL", "MANAGEMENT", "UNKNOWN") else "UNKNOWN"

    lev = data.get("leverage")
    lev = int(lev) if isinstance(lev, (int, float)) and float(lev).is_integer() else None

    conf = num(data.get("confidence"))
    if conf is not None:
        conf = max(0.0, min(1.0, conf))

    return Signal(
        pair=(data.get("pair") or None),
        direction=direction,
        entry=num(data.get("entry")),
        stop_loss=num(data.get("stop_loss")),
        take_profits=to_float_list(data.get("take_profits")),
        leverage=lev,
        quantity=num(data.get("quantity")),
        order_type=(data.get("order_type") or None),
        kind=kind,
        mgmt_action=(data.get("mgmt_action") or None),
        confidence=conf,
        valid=bool(data.get("valid", False)),
        raw_text=raw_text,
        notes=(data.get("notes") or None),
    )


class HermesParser:
    """Parses signals via a Hermes OpenAI-compatible proxy (no API key needed)."""

    def __init__(
        self,
        proxy_url: str | None = None,
        model: str | None = None,
        timeout: float = 90.0,
        bearer: str = "hermes",
    ):
        self.proxy_url = (proxy_url or os.environ.get("HERMES_PROXY_URL", DEFAULT_PROXY_URL)).rstrip("/")
        if not self.proxy_url.endswith("/chat/completions"):
            self.proxy_url = self.proxy_url.rstrip("/") + "/v1/chat/completions"
        self.model = model or os.environ.get("HERMES_VISION_MODEL", DEFAULT_MODEL)
        self.timeout = timeout
        self.bearer = bearer

    def _chat(self, messages: list[dict], max_tokens: int = 1024) -> str:
        body = {"model": self.model, "messages": messages, "max_tokens": max_tokens}
        resp = httpx.post(
            self.proxy_url,
            headers={"Authorization": f"Bearer {self.bearer}", "Content-Type": "application/json"},
            json=body,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def parse(self, text: str, image: str | bytes | None = None) -> Signal:
        """Parse caption `text` (and optional `image`) into a Signal.

        On any vision/path failure, transparently retries with a TEXT-ONLY call so
        a broken image or proxy never crashes the pipeline.
        """
        user_content: list[dict] = [{"type": "text", "text": text}]
        tried_vision = False
        if image is not None:
            try:
                mime, b64 = _b64_image(image)
                user_content.append(
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                )
                tried_vision = True
            except Exception:
                user_content = [{"type": "text", "text": text}]  # drop bad image

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]
        content = None
        try:
            content = self._chat(messages)
        except Exception:
            pass
        # If vision path failed/empty, retry text-only (if we sent an image).
        if (not content or not content.strip()) and tried_vision:
            messages = [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ]
            try:
                content = self._chat(messages)
            except Exception:
                content = None

        # Graceful degradation: if the model returned nothing usable, emit a
        # structured UNKNOWN with valid=false so the next step can skip it
        # (instead of crashing the pipeline). Raw text is echoed for traceability.
        if not content or not content.strip():
            return Signal(
                kind="UNKNOWN", valid=False,
                raw_text=text,
                notes="Hermes vision model returned no parseable content (free-model limit).",
            )
        data = parse_llm_json(content)
        sig = _coerce(data, raw_text=text)
        # Safety net: if LLM forgot `valid`, derive it.
        if not sig.valid:
            sig.valid = bool(
                sig.pair and (sig.direction or sig.entry is not None
                              or sig.stop_loss is not None or sig.take_profits)
            )
        return sig


def parse_signal(text: str, image: str | bytes | None = None, **kwargs) -> Signal:
    """Convenience: parse a single message (text + optional image)."""
    return HermesParser(**kwargs).parse(text, image)


def parse_signal_file(text: str, image: str | bytes | None = None, **kwargs) -> dict:
    """CLI-friendly: returns the Signal as a plain dict (JSON-ready)."""
    return parse_signal(text, image, **kwargs).to_dict()
