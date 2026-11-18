# FDEM

**Field-level Data Extraction Model.** Give it a document (text, a page image or a PDF page) and a list of fields. It returns one value per field. When the document does not state a field, the value is null and the response says why. When unsure, it leaves a field empty rather than guess.

[中文說明](README.zh-TW.md)

![How a request flows through fdem](docs/images/flow.svg)

- **Two open models.** `fdem-4b` and `fdem-9b` are fine-tuned from Qwen3.5-4B and Qwen3.5-9B. Both read text and page images.
- **An HTTP API and a Python library** around the models.
  - Typed fields: text, number, date, time, datetime, duration, and lists of values or of table rows.
  - Answers are checked against the source text whenever the request has text.
  - Dates, times and units are normalized.
  - Fields come back with the model's confidence and, for text, where the value appears.
- **A public benchmark.** It has 1,422 documents, every model's answers, and the blind verdicts behind the scores, so each number below can be recomputed ([benchmark/](benchmark/)).

## Results

The results come from the held-back half of the benchmark, English part. It has 343 documents: receipts, business PDFs, UK and US government forms, and UK company filings. The documents state 2,957 of the fields asked and leave 218 unstated. No model was trained on these documents; [benchmark/README.md](benchmark/README.md#how-the-held-back-half-was-used) says how they were used during development.

![Wrong or invented values per 100 fields](docs/images/results.svg)

| Model | Right | Wrong | Left blank | Filled where the document states nothing | Documents fully right |
|---|---|---|---|---|---|
| **fdem-9b** | 2,878 | 24 | 55 | **5 / 218** | 282 / 343 |
| **fdem-4b** | 2,846 | 32 | 79 | **5 / 218** | 257 / 343 |
| Qwen3.5-9B (untrained) | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 |
| Qwen3.5-4B (untrained) | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 |
| NuExtract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 |
| Gemma 4 31B (page text) | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 |
| Claude Haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 |
| Claude Sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 |

Every model answered the same documents. Every answer that differs from the gold was judged blind. `python benchmark/score.py` prints this table plus seven more models, and the same tables for Chinese (DRCD) and Japanese (JaWildText).

Here is how fdem compares with open models of 9B parameters or less:

- **Strength.** It has the fewest wrong or invented values: 0.91 per 100 fields for fdem-9b, against 1.54 for NuExtract3 and 1.67 for the untrained Qwen3.5-9B. On fields the document does not state, it fills 5 of 218. NuExtract3 and the untrained Qwen3.5 models fill 19 to 39, and Granite, LFM2 and GLiNER fill 48 to 119.
- **Cost.** When unsure, it leaves the field blank. So it answers fewer stated fields than its base model: 2,878 against 2,915 for the 9B. `null_reasons` and `confidence` show which blanks deserve a second look.
- **Limits.**
  - On photos and scans it sometimes misreads characters.
  - On US government forms it sometimes fills a long free-text field with the form's printed instructions.
  - Japanese is weaker. fdem-9b gets 55 of 1,077 Japanese receipt fields wrong, and fdem-4b fills 22 of 156 empty ones.

## Quick start

Requirements:

- Python 3.12.
- Page images and fast serving need an NVIDIA GPU on Linux with vLLM. Everything here was run on one RTX 5090 (32 GB), and `serve_vllm.sh` takes 90% of its memory. Smaller cards are untested; lower `--gpu-memory-utilization` and `--max-num-seqs` in the script to try one.
- `MODEL_DIR` is a local folder with the weights and `fdem.json`.
- PDF input needs Poppler (`apt install poppler-utils`).
- The transformers backend (`pip install "fdem[torch] @ git+https://github.com/davidleitw/fdem"`) reads text only.

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install . vllm==0.33.0                                # vLLM 0.33.0 measured every published number
MODEL_DIR=/path/to/fdem-9b ./examples/serve_vllm.sh      # vLLM on :8091, the fdem API on :8000
```

Both servers listen on 127.0.0.1 only. To reach the API from another machine, set `API_HOST=0.0.0.0` and put your own access control in front of it.

Send a document and the fields you want:

```bash
curl -s localhost:8000/v1/extract -H 'Content-Type: application/json' -d '{
  "state": "Invoice INV-1042 from Acme Trading Ltd.\nInvoice date: 2026-04-17\nTotal due: NT$3,480",
  "fields": {
    "invoice_number": {"type": "text"},
    "invoice_date":   {"type": "date"},
    "total_due":      {"type": "number"},
    "due_date":       {"type": "date", "instructions": "Payment due date"}
  }
}'
```

When the model reads the invoice correctly, the response contains these sections (the rest are omitted here):

```json
{
  "answers":      {"invoice_number": "INV-1042", "invoice_date": "2026-04-17", "total_due": 3480, "due_date": null},
  "null_reasons": {"due_date": "not_stated"},
  "spans":        {"invoice_number": [[8, 16]], "invoice_date": [[54, 64]], "total_due": [[79, 84]]},
  "checked":      {"invoice_number": "text", "invoice_date": "text", "total_due": "text", "due_date": "text"}
}
```

The omitted sections are `confidence`, `unresolved`, `inferred`, `dropped`, `model` and `usage`. The section below describes each one.

To skip the HTTP server, call the model from Python:

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("/path/to/fdem-9b")          # talks to a running vLLM server for the same model
result = extractor.extract(
    fields={"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}},
    image=Path("receipt.jpg").read_bytes(),
)
print(result["answers"], result["null_reasons"])
```

More examples are in [examples/](examples/):

- `invoice.json`, a request with table rows.
- `notice.json`, a Chinese notice. Its evening start time (晚上8點) comes back as 20:00, and its duration (2小時) as 2, in the hours unit the request asks for.
- `library_example.py`, the Python library.

## The API

`POST /v1/extract` takes these keys:

- `fields` (required): up to 20 fields, each `{"type", "instructions"?, "items"?, "format"?, "decimals"?, "unit"?, "min_confidence"?}`.
- The document, in one of these forms:
  - `state`, the text.
  - `image`, a PNG, JPEG or WebP in base64. Text may come along in `state`.
  - `pdf`, together with `page` and `mode` (`text`, `image` or `image_text`, the default).
- `reference_date` (optional), used to resolve "tomorrow" or "5 Aug".
- `min_confidence` (optional).

| Response key | What it holds |
|---|---|
| `answers` | Every field, typed and normalized. Null when there is no usable value. |
| `null_reasons` | Why each null is null: `not_stated`, `items_removed` (every item of a list was removed), or a reason recorded in `unresolved` or `dropped`. |
| `confidence` | 0 to 1, read from the model's own token probabilities. It ranks answers; it is not a calibrated probability. |
| `spans` | Where each value appears in the text, as character offsets. |
| `unresolved` | Something was found but could not be settled, such as conflicting values, a date like 05/03/2026, or a time without am/pm. |
| `inferred` | Values kept on a guess you may want to check, such as am/pm, or a year taken from `reference_date`. |
| `dropped` | Values the model gave that were removed, for example because they are not in the text. |
| `checked` | Whether each field was checked against text, or unchecked (an image with no text). |
| `model`, `usage` | The model and prompt version; prompt, cached and output tokens. |

The full contract, every limit and every error code are in the docstring of [fdem/serve.py](fdem/serve.py). Field names must be English (ASCII). The document and the answers can be in any language.

## Models

| Model | Base | Prompt version | Note |
|---|---|---|---|
| fdem-4b | Qwen3.5-4B | `general-v8-en` | The field list comes before the document, so a batch with one schema reuses the cached field list |
| fdem-9b | Qwen3.5-9B | `general-v7-en` | Fewest wrong or invented values among open models of 9B or less |

The weights will be published on Hugging Face. Each model folder holds an `fdem.json` that names the model's prompt version. The API reads it, so the model is always called the way it was trained. The weights are under Apache-2.0, as are the Qwen3.5 base models.

## Roadmap

v0.1, released:

- The two models.
- The API and the Python library.
- The benchmark, with all answers and verdicts.

Planned in this order, but not promised:

1. A "check this blank" flag. It marks blanks that are probably readable values, using the model's own probability of leaving the field empty.
2. Fewer blanks on filled US government forms and receipt identifiers.
3. JSON Schema input, nested fields, and a Mac (MLX) build.

## Development

```bash
pip install -e ".[torch]" pytest
python -m pytest            # no GPU or model weights needed
```

## Questions and bug reports

Open an [issue](https://github.com/davidleitw/fdem/issues). To have a benchmark document removed, open an issue too.

## Licence

The code is under Apache-2.0 ([LICENSE](LICENSE)). The benchmark documents keep their sources' licences, listed in [benchmark/README.md](benchmark/README.md#sources-and-licences).
