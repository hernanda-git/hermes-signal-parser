# hermes-signal-parser

A **minimal, clean** signal parser that turns a Telegram trading message
(**caption text + attached image**) into a single, valid **signal JSON** — ready
to hand to the next step in your pipeline.

It relies **entirely on a Hermes proxy** (OpenAI-compatible) using the **free**
vision model `stepfun/step-3.7-flash:free`. **No API key required** — the proxy
attaches your Hermes session's OAuth.

```json
{
  "pair": "WLDUSDT",
  "direction": "LONG",
  "entry": 0.414,
  "stop_loss": 0.4042,
  "take_profits": [0.4375],
  "leverage": null,
  "quantity": null,
  "order_type": null,
  "kind": "SIGNAL",
  "mgmt_action": null,
  "confidence": null,
  "valid": true,
  "raw_text": "$WLD $WLD LONG TRADE\n\nENTRY: 0.414\n\nTARGET: 0.4375\n\nSTOPLOSS: 0.4042",
  "notes": null
}
```

## Why this design
- **One dependency**: `httpx`. No OCR engine, no DB, no Telegram client — the
  LLM does the text+image understanding and structuring in one call.
- **Text + image together**: the chart image is sent alongside the caption, so
  ENTRY/SL/TP that live *in the image* are captured (not just typed text).
- **Graceful**: if the vision call fails or the (free) model returns nothing,
  it falls back to text-only, and if that also fails it returns a structured
  `valid:false` `UNKNOWN` JSON instead of crashing. The next step simply skips
  `valid:false`.
- **`valid` gate**: `true` only when there is a real, actionable idea
  (pair + a direction or at least one price level). Commentary/memes → `false`.

## Install

```bash
git clone https://github.com/hernanda-git/hermes-signal-parser.git
cd hermes-signal-parser
cp .env.example .env
uv run --with httpx python -m hermes_signal_parser --help
```

## Run the Hermes proxy (one-time per session)

```bash
hermes proxy start --provider nous --host 127.0.0.1 --port 8645
# listens at http://127.0.0.1:8645/v1/chat/completions
```

The default model `stepfun/step-3.7-flash:free` works **without Nous Portal
credits**. (Paid vision models on the proxy give higher reliability — set
`HERMES_VISION_MODEL` to one, e.g. `qwen/qwen3.8-flash`.)

## Usage

### CLI
```bash
# from text
python -m hermes_signal_parser --text '$WIF looking for pullback to around 0.174'

# text + image
python -m hermes_signal_parser --text '...' --image chart.jpg

# from stdin
echo '$BTC LONG ENTRY 64000 SL 63000 TP 66000' | python -m hermes_signal_parser
```

### Library
```python
from hermes_signal_parser import parse_signal

sig = parse_signal(text="$WLD LONG TRADE ENTRY 0.414", image="chart.jpg")
print(sig.to_json())          # pretty JSON string
d = sig.to_dict()             # plain dict
if d["valid"]:
    # proceed to the next step (e.g. place order / store)
    ...
```

## Output schema (`Signal`)

| field | type | notes |
|---|---|---|
| `pair` | str\|null | Binance futures symbol, e.g. `WIFUSDT`, `1000BONKUSDT`, `BTCUSDT` |
| `direction` | `"LONG"`\|`"SHORT"`\|null | only set for actual entry calls |
| `entry` / `stop_loss` | float\|null | |
| `take_profits` | list[float] | |
| `leverage` / `quantity` | int\|float\|null | |
| `order_type` | `"MARKET"`\|`"LIMIT"`\|null | |
| `kind` | `SIGNAL`\|`MANAGEMENT`\|`UNKNOWN` | |
| `mgmt_action` | str\|null | `TP1_PARTIAL` / `FULL_CLOSE` / `SL_TO_ENTRY` / `TP_MOVE` / `CLOSE_TRIGGER` |
| `confidence` | float 0..1\|null | LLM self-report |
| `valid` | bool | **gate for the next step** |
| `raw_text` | str\|null | original caption echoed for traceability |
| `notes` | str\|null | caveats (e.g. "levels read from chart image") |

## Caveats
- The free `stepfun` model is rate-limited and occasionally returns empty on
  certain prompts. The parser handles this gracefully (text-only retry →
  `valid:false` JSON). For production reliability, point `HERMES_VISION_MODEL`
  at a paid Nous-proxy vision model.
- This is a **Phase-1 parser only** — it emits structured JSON; it does not
  place orders, store data, or talk to Telegram. Wire those as the "next step".

See [SETUP.md](SETUP.md) for a from-scratch machine setup.
