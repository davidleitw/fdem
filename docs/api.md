**English** | [中文](api.zh-TW.md)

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
  - `pdf` in base64, with `page` (1-based, default 1) and `mode`: `text` uses the PDF's text layer, `image` the rendered page, `image_text` (default) both. PDF input needs Poppler (`apt install poppler-utils`, `brew install poppler`) and works on Linux and macOS, not Windows.
- `reference_date` (optional): the document's date, used to resolve "tomorrow" or "5 Aug".
- `min_confidence` (optional): fields whose confidence is below it come back null.

Limits: 20 fields, 200,000 characters of text, 24 MiB per image or PDF, 16,384 tokens per request (prompt plus answer). Over HTTP, a request without an image or PDF is also capped at 200,000 bytes of JSON body, so Chinese or Japanese text sent as UTF-8 reaches the cap at roughly 66,000 characters (fewer if the client writes non-ASCII characters as `\uXXXX` escapes). Field names must be English; the document and the answers can be in any language.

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

The result has the same keys as the HTTP response. Without vLLM, the transformers backend (`pip install ".[torch]"`) also reads images and PDF pages from the released model folders. It handles one request at a time.

`extract()` raises `fdem.ExtractionError`. Its `status` is the HTTP status, and `code`, `message` and `extra` correspond to the HTTP error body. The constructors raise `ValueError` for an unknown prompt version or a missing or invalid `fdem.json`, `OSError` for missing tokenizer files, or `fdem.extract.ModelServerError` (a `RuntimeError`) if the model server is unreachable or discovery fails to find exactly one usable model.

### OpenAI-compatible chat servers

Use `Extractor.chat()` with a local tokenizer directory and any OpenAI-compatible `/v1/chat/completions` server:

```python
extractor = Extractor.chat(
    "fdem-9b",
    server_url="http://127.0.0.1:8080/v1",
    model_id="the-id-from-/v1/models",
    server_kind="mlx_vlm",
)
```

The client sends fdem's system and user messages for both text and data-URL image inputs, uses temperature 0 and non-streaming generation, and checks the rendered prompt with the local tokenizer before sending it. It supports [llama-server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [Ollama's `/v1` compatibility API](https://docs.ollama.com/api/openai-compatibility), [mlx-vlm 0.7.9](https://pypi.org/project/mlx-vlm/0.7.9/) and [LM Studio](https://lmstudio.ai/docs/developer/openai-compat/chat-completions). The generic `chat` kind and `llama-server` send `chat_template_kwargs.enable_thinking=false`, the spelling vLLM and llama.cpp use. Ollama uses `reasoning_effort="none"` and mlx-vlm uses `enable_thinking=false`. LM Studio's documented chat payload has no per-request thinking switch, so use a non-thinking model or template there.

Confidence is read only when the response contains OpenAI-shaped per-token `logprobs.content` that aligns with the local tokenizer. Ollama's current OpenAI-compatible endpoint accepts and may return these logprobs; LM Studio's documented chat endpoint does not expose them. When logprobs are absent or cannot be aligned, `Extractor.chat()` includes each requested field in `confidence` with a `null` value. A `min_confidence` gate still rejects a filled value whose confidence is null.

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
as `image`, `pdf`, `page` or `reference_date`. Pass the documents as a list or
another iterable; a single string, bytes or mapping raises `TypeError`. The
batch shares one field list and returns the usual responses or per-document
exceptions in input order.
With vLLM, up to `max_workers` documents run at once
(default 32, the `--max-num-seqs` of serve_vllm.sh), and the first text request
primes the cache (see [Faster repeated requests](#faster-repeated-requests)).
The chat backend runs the first document alone, then at most `max_workers` at
once (default 8). Transformers runs them one by one.
On a chat runtime that handles one request at a time, the rest wait in its
queue and each request must finish within fdem's 300-second timeout, so lower
`max_workers` on slow hardware.

The HTTP API accepts one document per request. Send concurrent `POST /v1/extract`
requests with the same `fields`. The vLLM and chat backends handle them in
parallel. With vLLM, the API primes the cache the first time it sees a field
list, so concurrent requests with the same `fields` reuse the shared start.
Transformers handles them one at a time. Each request succeeds or fails on its
own, so retry only the failed ones.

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
Set their `unit` to `months` or `years` for calendar durations. Nullable fields
such as `Optional[X]` and `X | None` map like `X`. Booleans, enums, other unions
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

Requests with the same field list share the start of their prompt: fdem's instructions and the field list (for fdem-9b only the instructions, because its document comes before the fields). vLLM can keep that start computed and skip it on later requests. `usage.cached_tokens` in each response shows how many prompt tokens were reused.

On Qwen3.5-based models this takes three things. `examples/serve_vllm.sh` and the library do all three:

1. `--enable-prefix-caching` keeps recently computed prompt starts.
2. `--prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint`. Qwen3.5's recurrent layers keep one running state instead of an entry per token, and vLLM can reuse a start only where it saved that state. By default it saves the state every 576 tokens, more than the shared start of a short field list. These two flags let it save the state at the end of a shared start, in steps of 64 tokens.
3. A priming request. The first time an `Extractor` sees a field list, it sends the shared start alone (1 output token) before the real request. Later requests with that field list continue from the saved state. This covers `extract()`, `extract_many()` and the HTTP API. Page images and PDF pages are sent without priming: the image makes up most of their prompt.

![Median prompt tokens on the English receipts as text: fdem-4b's shared start is 449 of 749 tokens and ends before 576, where vLLM saves the state with prefix caching alone, so nothing is reused that way; fdem-9b's is 1,025 of 1,515 and passes 576, so prefix caching alone reuses 576 tokens. With the two flags and one priming request, the state is saved at the end of each shared start.](images/cache-resume.svg)

On 30 receipts as text with one field list, one RTX 5090, 32 requests in flight and MTP speculative decoding on, documents per second on the vLLM server alone went from 21.7 to 32.3 for fdem-4b and from 6.7 to 12.3 for fdem-9b. Every batch and model, with NuExtract3 under the same setup: [results.md](results.md#one-field-list-over-many-documents).

The gain comes when requests overlap, as in `extract_many` or concurrent HTTP requests. Through `extract_many`, the priming request took fdem-4b from 20.4 to 27.5 documents per second on the English receipts. Requests sent one at a time do not speed up: with priming, fdem-4b's got about 15% slower.

If you start vLLM with your own command, add the flags of steps 1 and 2 (and `--enable-prompt-tokens-details`, which fills `usage.cached_tokens`). Without them the priming request still goes out, once per field list, but short field lists reuse nothing. If you only ever send one request at a time, leave the flags out.

fdem-9b also reuses the document: ask the same document for different field lists in separate requests, and the later requests skip recomputing most of it.

## GPU

All published vLLM numbers were measured on one RTX 5090 (32 GB) with vLLM 0.33.0. vLLM needs more GPU memory than the weights: it also holds the context of each request (prompt plus answer, up to 16,384 tokens) and its cache. The weights alone take:

| Model | Weights | Runtime |
|---|---|---|
| fdem-9b | 19.3 GB | vLLM |
| fdem-9b-FP8 | 14.0 GB | vLLM |
| fdem-4b | 9.3 GB | vLLM |
| fdem-4b-FP8 | 6.8 GB | vLLM |
| fdem-9b-GGUF | Q8_0 9.5 GB or Q4_K_M 5.6 GB, plus the vision projector (0.92 GB) for page images | llama.cpp, Ollama, LM Studio |
| fdem-4b-GGUF | Q8_0 4.5 GB or Q4_K_M 2.7 GB, plus the vision projector (0.68 GB) for page images | llama.cpp, Ollama, LM Studio |

On a Mac with Apple Silicon, use the MLX copies with mlx-vlm ([cookbook](cookbook.md#mac-with-mlx)). How to run the GGUF files: [cookbook](cookbook.md#local-runtimes-through-the-generic-backend); the most GPU memory they used with llama-server on the RTX 5090: [results.md](results.md#speed).

To try a smaller card with vLLM, start from a smaller model in the table and edit `examples/serve_vllm.sh`: lower `--max-num-seqs` (how many requests run at once, 32 there), and lower `--gpu-memory-utilization` (the share of the card vLLM takes, 0.90 there) if other programs use part of the card. Keep `--max-model-len` at 16384 or more; fdem's longest requests need it.
