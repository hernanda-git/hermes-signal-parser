"""CLI: parse a signal from text + optional image, print signal JSON.

Examples:
    python -m hermes_signal_parser --text '$WIF looking for pullback to around 0.174'
    python -m hermes_signal_parser --text '...' --image chart.jpg
    echo '$WLD LONG ENTRY 0.414 TARGET 0.4375 SL 0.4042' | python -m hermes_signal_parser
"""

from __future__ import annotations

import argparse
import sys

from .core import HermesParser


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Parse a Telegram trading signal (text + image) via Hermes proxy.")
    ap.add_argument("--text", default=None, help="Caption text. If omitted, read from stdin.")
    ap.add_argument("--image", default=None, help="Path to the attached signal image (optional).")
    ap.add_argument("--proxy-url", default=None, help="Hermes proxy URL (env HERMES_PROXY_URL).")
    ap.add_argument("--model", default=None, help="Vision model (env HERMES_VISION_MODEL).")
    args = ap.parse_args(argv)

    text = args.text
    if text is None:
        text = sys.stdin.read().strip()
    if not text:
        print("error: no --text and stdin empty", file=sys.stderr)
        return 2

    sig = HermesParser(proxy_url=args.proxy_url, model=args.model).parse(text, args.image)
    print(sig.to_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
