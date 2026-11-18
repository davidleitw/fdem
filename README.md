<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png">
  <img alt="FDEM: read the page, fill what's there, say what isn't" src="docs/images/banner-light.png">
</picture>

**Field-level Data Extraction Model.** Give it a document (text, a page image or a PDF page) and a list of fields. It returns one value per field. When the document does not state a field, the value is null and the response says why. When unsure, it leaves a field empty rather than guess. Field names must be English; the document and the answers can be in any language.

Models on Hugging Face: [fdem-4b](https://huggingface.co/davidleitw/fdem-4b), [fdem-9b](https://huggingface.co/davidleitw/fdem-9b). Benchmark: [fdem-benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark). [中文說明](README.zh-TW.md)

https://github.com/user-attachments/assets/c5054a24-deb2-486d-99ec-03c9faa487e0

![How a request flows through fdem](docs/images/flow.svg)

- **Two open models.** `fdem-4b` and `fdem-9b` are fine-tuned from Qwen3.5-4B and Qwen3.5-9B. Both read text and page images.
- **An HTTP API and a Python library** around the models.
  - Typed fields: text, number, date, time, datetime, duration, and lists of values or of table rows.
  - Answers are checked against the document text whenever there is text; values not found in it are dropped.
  - Dates, times and units are normalized.
  - Each field comes back with a confidence score and, when there is text, where the value appears in it.
- **A public benchmark.** It has 1,422 documents, every model's answers, and the reviewers' judgment on every answer that did not match the expected answer exactly, so each number below can be recomputed ([benchmark/](benchmark/)).

## Results

The benchmark has two halves: a development half (489 documents), used to compare versions while building the models, and a held-back half (933 documents), kept for the published scores. The table covers the English documents of the held-back half: 343 receipts, business PDFs, UK and US government forms, and UK company filings. They state 2,957 of the fields asked and leave 218 unstated. No model was trained on these documents; [benchmark/README.md](benchmark/README.md#how-the-held-back-half-was-used) says how they were used during development.

![Wrong or invented values per 100 fields](docs/images/results.svg)

Right, Wrong and Left blank count the 2,957 stated fields. The next column counts the 218 unstated ones.

| Model | Right | Wrong | Left blank | Filled where the document states nothing | Documents fully right |
|---|---|---|---|---|---|
| **fdem-9b** | 2,878 | 24 | 55 | **5 / 218** | 282 / 343 |
| **fdem-4b** | 2,846 | 32 | 79 | **5 / 218** | 257 / 343 |
| Qwen3.5-9B (base model) | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 |
| Qwen3.5-4B (base model) | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 |
| NuExtract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 |
| *Larger or hosted, for reference* | | | | | |
| Gemma 4 31B (text input only) | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 |
| Claude Haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 |
| Claude Sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 |

Every model answered the same documents. Answers that did not match the expected answer were judged by reviewers who did not know which model wrote them. `python benchmark/score.py` prints this table for all 15 models, and the same tables for Chinese (DRCD) and Japanese (JaWildText).

Here is how fdem compares with open models of 9B parameters or less:

- **Strength.** It has the fewest wrong or invented values (wrong answers plus values filled for fields the document does not state): 0.91 per 100 fields for fdem-9b, against 1.54 for NuExtract3 and 1.67 for the base Qwen3.5-9B. On fields the document does not state, it fills 5 of 218. NuExtract3 and the base Qwen3.5 models fill 19 to 39, and Granite, LFM2 and GLiNER fill 48 to 119.
- **Cost.** When unsure, it leaves the field blank. So it gets fewer stated fields right than its base model: 2,878 against 2,915 for the 9B. Each blank comes with a reason and a confidence score; a low score marks a blank worth a second look.
- **Limits.**
  - On photos and scans it sometimes misreads characters.
  - On US government forms it sometimes fills a long free-text field with the form's printed instructions.
  - Japanese is weaker. fdem-9b gets 55 of 1,077 Japanese receipt fields wrong, and fdem-4b fills 22 of 156 fields the receipts do not state.

## Models

| Model | Base | When to pick it |
|---|---|---|
| [fdem-9b](https://huggingface.co/davidleitw/fdem-9b) | Qwen3.5-9B | Fewest wrong or invented values among open models of 9B or less |
| [fdem-4b](https://huggingface.co/davidleitw/fdem-4b) | Qwen3.5-4B | Smaller. It puts the field list before the document, so vLLM reuses it from cache across documents with the same fields |

Each model folder includes `fdem.json`; the API reads it to call the model with the prompt it was trained on.

## Quick start

Requirements:

- Python 3.12.
- Page images and fast serving need an NVIDIA GPU on Linux with vLLM. All published numbers were measured on one RTX 5090 (32 GB). Smaller cards are untested; lower `--gpu-memory-utilization` and `--max-num-seqs` in `examples/serve_vllm.sh` to try one.
- PDF input needs Poppler (`apt install poppler-utils`).
- Without vLLM, the transformers backend (`pip install ".[torch]"`) reads text only.

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install . vllm==0.33.0                         # all published numbers were measured with vLLM 0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM on :8091, the fdem API on :8000
```

The script starts two processes: vLLM, which runs the model, and the fdem API, which builds the prompt and then checks and converts the answers. Both listen on 127.0.0.1 only. To reach the API from another machine, set `API_HOST=0.0.0.0` and put your own access control in front of it.

Send the document text in `state`, and the fields you want:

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

The response, shortened:

```json
{
  "answers":      {"invoice_number": "INV-1042", "invoice_date": "2026-04-17", "total_due": 3480, "due_date": null},
  "null_reasons": {"due_date": "not_stated"},
  "spans":        {"invoice_number": [[8, 16]], "invoice_date": [[54, 64]], "total_due": [[79, 84]]},
  "checked":      {"invoice_number": "text", "invoice_date": "text", "total_due": "text", "due_date": "text"}
}
```

The invoice gives no due date, so `due_date` is null with reason `not_stated`. `NT$3,480` became the number 3480. `spans` gives each value's character offsets in `state`. The other keys are described under [The API](#the-api).

To skip the HTTP server, call the model from Python:

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")          # uses the vLLM server started above (default http://127.0.0.1:8091)
result = extractor.extract(
    fields={"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}},
    image=Path("receipt.jpg").read_bytes(),
)
print(result["answers"], result["null_reasons"])
```

More examples are in [examples/](examples/):

- `invoice.json`, a request with table rows.
- `notice.json`, a Chinese notice: 晚上8點 (8 pm) comes back as `20:00`, and 2小時 (2 hours) as `2` because the request asks for hours.
- `api_request.sh`, which sends one of these files to a running API: `./examples/api_request.sh examples/notice.json`.
- `library_example.py`, the Python library.

## The API

`POST /v1/extract` takes these keys:

- `fields` (required): up to 20 fields, each `{"type", "instructions"?, "items"?, "format"?, "decimals"?, "unit"?, "min_confidence"?}`.
  - `instructions`: a description for the model.
  - `items`: for a list, the item type or the table columns.
  - `format`: how a date or time is written, e.g. `%d/%m/%Y`.
  - `decimals`: rounding for numbers.
  - `unit`: the unit for a duration (required there).
  - `min_confidence`: this field's own threshold, overriding the top-level one.
- The document, in one of these forms:
  - `state`, the text.
  - `image`, a PNG, JPEG or WebP in base64. Text may come along in `state`.
  - `pdf` in base64, with `page` (1-based, default 1) and `mode`: `text` uses the PDF's text layer, `image` the rendered page, `image_text` (default) both.
- `reference_date` (optional): the document's date, used to resolve "tomorrow" or "5 Aug".
- `min_confidence` (optional): fields whose confidence is below it come back null.

Limits: 20 fields, 200,000 characters of text, 24 MiB per image or PDF, 16,384 tokens per request (prompt plus answer).

| Response key | What it holds |
|---|---|
| `answers` | Every field, typed and normalized. Null when there is no usable value. |
| `null_reasons` | Why each null is null: `not_stated`, `items_removed` (every item of a list was removed), or a reason recorded in `unresolved` or `dropped`. |
| `confidence` | 0 to 1, read from the model's own token probabilities. Use it to sort answers; it is not the chance of being right. |
| `spans` | Where each value appears, as character offsets into `state` (for a PDF, into the page text the response returns in `state`). |
| `unresolved` | Something was found but could not be settled, such as conflicting values, a date like 05/03/2026, or a time without am/pm. |
| `inferred` | Values kept in `answers` that rest on a guess, such as am/pm or a year taken from `reference_date`. |
| `dropped` | Values the model gave that were removed, for example because they are not in the text. |
| `checked` | `text` if the value was checked against the document text; `unchecked` when the input was an image with no text. |
| `model`, `usage` | The model name and prompt version; token counts (prompt, cached, output). |

The full contract, every limit and every error code are in the docstring of [fdem/serve.py](fdem/serve.py).

## Roadmap

Planned in this order, but not promised:

1. A "check this blank" flag. It marks blanks that are probably readable values, using the probability the model gave to leaving the field empty.
2. Fewer blanks on filled US government forms and receipt identifiers.
3. JSON Schema input, nested fields, and a Mac (MLX) build.

## Development

```bash
pip install -e . pytest
python -m pytest            # no GPU or model weights needed
```

## Questions and bug reports

Open an [issue](https://github.com/davidleitw/fdem/issues). To have a benchmark document removed, open an issue too.

## Licence

Code and weights are under Apache-2.0 ([LICENSE](LICENSE)), the same licence as the Qwen3.5 base models. The benchmark documents keep their sources' licences, listed in [benchmark/README.md](benchmark/README.md#sources-and-licences).
