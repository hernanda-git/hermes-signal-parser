"""Offline tests for the deterministic parts (no Hermes proxy needed).

The live vision call is covered manually (see README); these lock the
JSON-shaping and graceful-degradation logic so refactors can't break it.
"""

from __future__ import annotations

from hermes_signal_parser.core import _coerce
from hermes_signal_parser.models import Signal, parse_llm_json


def test_parse_llm_json_strips_fence():
    assert parse_llm_json('```json\n{"pair":"BTCUSDT"}\n```') == {"pair": "BTCUSDT"}


def test_parse_llm_json_handles_prose():
    assert parse_llm_json('here you go: {"kind":"SIGNAL","valid":true} done') == {
        "kind": "SIGNAL",
        "valid": True,
    }


def test_parse_llm_json_raises_on_empty():
    try:
        parse_llm_json("")
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_coerce_signal_full():
    d = {
        "pair": "WLDUSDT", "direction": "long", "entry": "0.414",
        "stop_loss": 0.4042, "take_profits": ["0.4375", 0.45],
        "leverage": 10, "order_type": "MARKET", "kind": "signal",
        "mgmt_action": None, "confidence": 0.8, "valid": True,
        "notes": "clean",
    }
    s = _coerce(d, raw_text="x")
    assert s.pair == "WLDUSDT"
    assert s.direction == "LONG"
    assert s.entry == 0.414
    assert s.stop_loss == 0.4042
    assert s.take_profits == [0.4375, 0.45]
    assert s.leverage == 10
    assert s.order_type == "MARKET"
    assert s.kind == "SIGNAL"
    assert s.confidence == 0.8
    assert s.valid is True


def test_coerce_clamps_confidence():
    s = _coerce({"pair": "BTCUSDT", "confidence": 5, "valid": False}, raw_text="x")
    assert s.confidence == 1.0
    s2 = _coerce({"pair": "BTCUSDT", "confidence": -1, "valid": False}, raw_text="x")
    assert s2.confidence == 0.0


def test_coerce_take_profits_string():
    s = _coerce({"take_profits": "0.1, 0.2, 0.3", "valid": False}, raw_text="x")
    assert s.take_profits == [0.1, 0.2, 0.3]


def test_coerce_normalizes_bad_direction():
    s = _coerce({"direction": "sideways", "valid": False}, raw_text="x")
    assert s.direction is None


def test_signal_to_json_roundtrip():
    s = Signal(pair="BTCUSDT", direction="LONG", entry=64000.0, valid=True)
    import json
    back = json.loads(s.to_json())
    assert back["pair"] == "BTCUSDT"
    assert back["entry"] == 64000.0
    assert back["valid"] is True
