# The API and the Python library

Start the model as in the [quick start](../README.md#quick-start). `examples/serve_vllm.sh` runs two processes: vLLM on port 8091, which runs the model, and the fdem API on port 8000, which builds the prompt and then checks and converts the answers. Both listen on 127.0.0.1 only. To reach the API from another machine, set `API_HOST=0.0.0.0` and put your own access control in front of it.

## Request

`POST /v1/extract` takes these keys:

- `fields` (required): up to 20 fields, each `{"type", "instructions"?, "items"?, "format"?, "decimals"?, "unit"?, "min_confidence"?}`.
  - `type`: `text`, `number`, `date`, `time`, `datetime`, `duration`, or `list`.
  - `instructions`: a description for the model.
  - `items`: for a list, the item type or the table columns.
  - `format`: how a date or time is written, e.g. `%d/%m/%Y`.
  - `decimals`: rounding for numbers.
  - `unit`: the unit for a duration (required there).
  - `min_confidence`: this field's own threshold, overriding the top-level one.
- The document, in one of these forms:
  - `state`, the text.
  - `image`, a PNG, JPEG or WebP in base64. Text may come along in `state`.
  - `pdf` in base64, with `page` (1-based, default 1) and `mode`: `text` uses the PDF's text layer, `image` the rendered page, `image_text` (default) both. PDF input needs Poppler (`apt install poppler-utils`).
- `reference_date` (optional): the document's date, used to resolve "tomorrow" or "5 Aug".
- `min_confidence` (optional): fields whose confidence is below it come back null.

Limits: 20 fields, 200,000 characters of text, 24 MiB per image or PDF, 16,384 tokens per request (prompt plus answer). Field names must be English; the document and the answers can be in any language.

## Response

| Key | What it holds |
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

`GET /v1/health` reports whether the model server is ready and which prompt version is in use. Both endpoints, including their limits and error codes, are described in [openapi.yaml](openapi.yaml) and the docstring of [fdem/serve.py](../fdem/serve.py).

## Python library

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")          # the vLLM server from serve_vllm.sh (default http://127.0.0.1:8091)
result = extractor.extract(
    fields={"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}},
    image=Path("receipt.jpg").read_bytes(),
)
print(result["answers"], result["null_reasons"])
```

The result carries `answers`, `null_reasons`, `confidence` and `spans` as in the HTTP response. Without vLLM, the transformers backend (`pip install ".[torch]"`) also reads images and PDF pages from the released model folders. It handles one request at a time; fdem-4b took a median 5 s per benchmark page image on an RTX 5090.

### Batch extraction

```python
results = extractor.extract_many(
    {"seller": {"type": "text"}},
    ["Seller: Acme.", {"image": Path("receipt.jpg").read_bytes()}],
    max_workers=4,
)
for result in results:
    if isinstance(result, Exception):
        print(result)
    else:
        print(result["answers"])
```

Each document is a text string or a mapping of arguments to `extract()`, such
as `image`, `pdf`, `page` or `reference_date`. The batch shares one field list
and returns the usual responses or per-document exceptions in input order.
With vLLM, the first document runs alone so later requests can reuse its
prompt prefix when they share one. The rest run with at most `max_workers`
concurrent requests (default 8). The transformers backend runs every document
sequentially.

### Fields from a schema

```python
from fdem import fields_from_json_schema

fields = fields_from_json_schema({
    "type": "object",
    "properties": {
        "invoice_date": {"type": "string", "format": "date", "description": "Date issued"},
        "total_due": {"type": "number", "description": "Total amount due"},
    },
})
```

Use `fields_from_pydantic(Invoice)` for a Pydantic v2 model class. Pydantic is optional.
Descriptions become field instructions. The helpers accept strings (including
`date`, `time`, `date-time` and `duration`), numbers, integers, arrays of these
types, and arrays of flat objects made of these scalar types. Numbers and
integers both use fdem's `number` type. Duration fields use seconds by default.
Set their `unit` to `months` or `years` for calendar durations. Unsupported
shapes such as booleans, enums, unions (including Pydantic `Optional` types)
and nested objects raise a `ValueError` that identifies the property. The
generated fields use fdem's output rules, including nulls for missing values.

## Examples

[examples/](../examples/) holds:

- `invoice.json`, a request with table rows.
- `notice.json`, a Chinese notice: 晚上8點 (8 pm) comes back as `20:00`, and 2小時 (2 hours) as `2` because the request asks for hours.
- `api_request.sh`, which sends one of these files to a running API: `./examples/api_request.sh examples/notice.json`.
- [`extract.mjs`](../examples/extract.mjs) sends the sample invoice text and a base64 page image using only Node.js 18+ and `fetch`. Run `node examples/extract.mjs invoice.png` with a PNG, JPEG or WebP invoice page. Both HTTP examples use `API_URL` if set.
- `library_example.py`, the Python library.

## Faster repeated requests

vLLM keeps the opening of recent prompts in a cache. A request that starts the same way skips reading that part again, and `usage.cached_tokens` shows how much was reused. `serve_vllm.sh` turns this on; there is nothing to configure.

What is shared depends on the model's prompt layout:

- **fdem-9b puts the document first.** Ask the same document for different fields in separate requests, and the later requests reuse the document. On a page image, later fields took about a quarter of the time of the first (measured on an earlier build of the 9B with the same layout, one RTX 5090).
- **fdem-4b puts the field list first.** Send many documents with the same field list, and each request reuses the instructions and fields. With 32 requests in flight, text documents with a long field list ran about 1.5 times as many documents per second. Page images and short field lists gain little, because the shared part is a small share of the prompt.

## GPU

All published numbers were measured on one RTX 5090 (32 GB) with vLLM 0.33.0. Smaller cards are untested; lower `--gpu-memory-utilization` and `--max-num-seqs` in `examples/serve_vllm.sh` to try one.
