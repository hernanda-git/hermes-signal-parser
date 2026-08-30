# Setup — hermes-signal-parser on a fresh machine

## 1. Prerequisites
- **uv** — https://docs.astral.sh/uv/getting-started/
- **Hermes** with the proxy available (the Hermes agent on this machine / a VPS)
- Python 3.11+

## 2. Get the code
```bash
git clone https://github.com/hernanda-git/hermes-signal-parser.git
cd hermes-signal-parser
cp .env.example .env
```

## 3. Start the Hermes proxy (the only "backend" this project needs)
```bash
hermes proxy start --provider nous --host 127.0.0.1 --port 8645
```
- Listens at `http://127.0.0.1:8645/v1/chat/completions` (OpenAI-compatible).
- **No API key** — the proxy uses your Hermes session OAuth.
- Default vision model is the **free** `stepfun/step-3.7-flash:free` (works
  without Nous Portal credits). Override with `HERMES_VISION_MODEL` if you have
  paid credits and want higher reliability.

Verify it's up:
```bash
curl -s http://127.0.0.1:8645/v1/models | head -c 200
```

## 4. Run
```bash
# text only
uv run --with httpx python -m hermes_signal_parser --text '$WLD LONG TRADE ENTRY 0.414'

# text + image (levels may live in the chart)
uv run --with httpx python -m hermes_signal_parser --text '...' --image chart.jpg
```

## 5. Library use
```python
from hermes_signal_parser import parse_signal
sig = parse_signal(text="...", image="chart.jpg")
if sig.to_dict()["valid"]:
    # hand to the next step
    ...
```

## 6. Troubleshooting
- **`valid:false`, notes "returned no parseable content"** → the free model
  returned empty (rate limit / prompt refused). Retry, or set a paid
  `HERMES_VISION_MODEL`. The parser still emits a valid JSON (not a crash).
- **Connection refused on :8645** → the proxy isn't running; run step 3.
- **Wrong port** → proxy listens on **8645**, not 8377.

## Files to copy to a new machine
```
hermes-signal-parser/
├── .env            (per-machine; gitignored)
├── pyproject.toml
└── src/hermes_signal_parser/
```
That's it — no DB, no Tesseract, no Telegram client. Just the proxy.
