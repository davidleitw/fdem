![FDEM: read the page, fill what's there, say what isn't](docs/images/banner-light.png)

**English** | [中文說明](README.zh-TW.md)

**fdem (Field-level Data Extraction Model)** reads one document and fills in the fields you list, such as an invoice number, a date or a total. The document can be text, a page image or one PDF page. Each field gets one value of the type you asked for, such as a number or a date. The models are trained to return null for a field the document does not state, and the response says why. For text input each value also comes with where it appears in the text, and with a confidence score when the runtime returns token probabilities. fdem is two models, fdem-4b and fdem-9b, fine-tuned (trained further) from Qwen3.5-4B and Qwen3.5-9B, plus a Python package that builds the prompt the models were trained on and checks their answers.

Models: [fdem-4b](https://huggingface.co/davidleitw/fdem-4b), [fdem-9b](https://huggingface.co/davidleitw/fdem-9b). Benchmark: [fdem-benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark).

https://github.com/user-attachments/assets/d6be7e05-9360-409c-9429-086727cc5445

![A document and a schema (invoice_number as text, total_due as number, due_date as date) go into fdem-4b or fdem-9b. The result holds "INV-1042", 3480 read from NT$3,480, and null for due_date because the document does not state it](docs/images/flow.svg)

## What it does well

The numbers come from two benchmark sets (test documents with expected answers, described below). The held-back half is 933 documents kept out of training, 343 of them English. The real-usage set is 198 business, legal, government and web documents. "Open models" means 9B-class or smaller models with downloadable weights that we ran on the same documents.

- **It rarely fills a field the document does not state.** Fields the document leaves empty that a model filled anyway: on the English held-back documents, 8 (fdem-9b) and 7 (fdem-4b) of 218, against 19 to 119 for the open models. On the real-usage set, 21 of 389 for both, against 67 (Qwen3.5-9B), 77 (NuExtract3) and 92 (Qwen3.5-4B), the open models run there. On Japanese held-back receipts, 6 (fdem-9b) and 8 (fdem-4b) of 156, against 38 to 107 (LFM2 1.2B Extract fills 5, but leaves 1,061 of the 1,077 stated fields blank).
- **Fewest wrong answers plus filled empty fields among the open models on English and real-usage documents.** Wrong answers plus filled empty fields, per 100 fields: on the English held-back documents fdem-9b 0.85 and fdem-4b 1.17, then NuExtract3 at 1.54 and Qwen3.5-9B, the base model fdem-9b was trained from, at 1.67. On the real-usage set fdem-9b 6.29 and fdem-4b 6.62, then Qwen3.5-9B at 7.78.
- **Fast when many documents share one field list.** Their prompts start the same way, so fdem sends that start once and the vLLM server (the program that runs the model) reuses it for every document. This reuse is the prompt cache. On 30 receipts as text, one RTX 5090, 32 requests in flight and vLLM's MTP speculative decoding on, the vLLM server alone without and with the prompt cache: fdem-4b 21.7 → 32.3 documents per second, fdem-9b 6.7 → 12.3. NuExtract3 under the same setup goes from 27.2 to 31.5, so fdem-4b ends up as fast even though its prompt is 1.5 times as long.
- **Answers you can check.** The API returns the position in the text of each value it finds (for text input), a reason for each null, and a confidence score (when the runtime returns token probabilities). A value that does not appear in the document text is removed and listed under `dropped`. The reason for a null is the model's own judgement, and the text check catches values that are not in the document, not values read from the wrong place.

## Quick start

These steps install fdem, start a model and read an invoice. You need Python 3.12 or later. The package is on PyPI as `fdem-extract` (`pip install fdem-extract`; you still `import fdem`). The steps below also use the serving script in the repository, so clone it and install from there:

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install .
```

### 1. Start the model

On Linux with an NVIDIA GPU, run the model with vLLM. fdem-9b's weights alone take 19.3 GB, and vLLM needs more GPU memory than the weights: it also holds the context of each request (prompt plus answer) and its cache. On a smaller GPU, use fdem-4b (9.3 GB) or a smaller FP8 copy of the weights, fdem-9b-FP8 (14.0 GB) or fdem-4b-FP8 (6.8 GB): put its name in place of `fdem-9b` in the commands and code below. Every vLLM number in this README was measured on one RTX 5090 (32 GB).

```bash
pip install . vllm==0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM on :8091, the fdem API on :8000
```

When it prints a line starting with `ready:`, leave it running and use a second terminal in the same folder for the steps below.

No NVIDIA GPU, or not enough GPU memory? The GGUF files are smaller still (Q4_K_M: 5.6 GB for the 9B and 2.7 GB for the 4B, plus a vision projector of 0.92 GB or 0.68 GB for page images) and run in llama.cpp, Ollama or LM Studio. On a Mac with Apple Silicon, use the MLX copies. Both are in [llama.cpp, Ollama, LM Studio and MLX](#llamacpp-ollama-lm-studio-and-mlx). To run the model inside Python instead, see [without vLLM](#without-vllm).

### 2. Read fields from a document

```python
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")   # the folder you downloaded; the model itself runs in the vLLM server

invoice = """Invoice INV-1042 from Acme Trading Ltd.
Invoice date: 2026-04-17
Total due: NT$3,480"""

result = extractor.extract(
    state=invoice,                       # the document text
    fields={                             # what to read from it
        "invoice_number": {"type": "text"},
        "invoice_date": {"type": "date"},
        "total_due": {"type": "number"},
        "due_date": {"type": "date", "instructions": "Payment due date"},
    },
)
print(result["answers"])
print(result["null_reasons"])
```

```text
{'invoice_number': 'INV-1042', 'invoice_date': '2026-04-17', 'total_due': 3480, 'due_date': None}
{'due_date': 'not_stated'}
```

The invoice gives no due date, so `due_date` is None and `null_reasons` says why (`not_stated`). `NT$3,480` became the number 3480. The result also holds `spans` (where each value is in the text) and `confidence`; every key is in [docs/api.md](docs/api.md#response).

### 3. The same request over HTTP

The fdem API on port 8000 takes the same document and fields as JSON:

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

`spans` are character offsets in `state`: characters 8 to 16 are `INV-1042`. Images go in `image` (base64) and PDF pages in `pdf` with `page`; see [docs/api.md](docs/api.md).

### 4. Describe the fields

Each field has an English name and a `type`. `instructions` is optional and tells the model what the field means. Up to 20 fields per request.

| `type` | The answer | Example |
|---|---|---|
| `text` | the text as the document writes it | `{"type": "text", "instructions": "Supplier company name"}` |
| `number` | a number (`NT$3,480` gives 3480) | `{"type": "number", "decimals": 2}` |
| `date` | `YYYY-MM-DD`, or your own `format` | `{"type": "date", "format": "%d/%m/%Y"}` |
| `time` | `HH:MM` or `HH:MM:SS`, 24-hour | `{"type": "time"}` |
| `datetime` | `YYYY-MM-DDTHH:MM` | `{"type": "datetime"}` |
| `duration` | a number in `unit` (seconds, minutes, hours, days, weeks, months or years) | `{"type": "duration", "unit": "hours"}` |
| `list` | a list of `items` (text unless you name another type) | `{"type": "list", "items": "date"}` |

A table is a list whose `items` are columns:

```python
"line_items": {"type": "list", "instructions": "Invoice line items",
               "items": {"description": {"type": "text"}, "amount": {"type": "number"}}}
```

### 5. Many documents with one field list

`extract_many` runs one field list over many documents, for example one invoice layout over a folder of invoices:

```python
fields = {"invoice_number": {"type": "text"}, "total_due": {"type": "number"}}
invoices = [
    "Invoice INV-1042 from Acme Trading Ltd. Total due: NT$3,480",
    "Invoice INV-1043 from Blue Harbor Co. Amount payable: NT$12,600",
    "Receipt from Corner Cafe, paid in cash: NT$180",
]
# A folder of text files works the same way (after from pathlib import Path):
# invoices = [path.read_text() for path in sorted(Path("invoices").glob("*.txt"))]

for result in extractor.extract_many(fields, invoices):
    if isinstance(result, Exception):    # one failed document does not stop the batch
        print("failed:", result)
    else:
        print(result["answers"])
```

```text
{'invoice_number': 'INV-1042', 'total_due': 3480}
{'invoice_number': 'INV-1043', 'total_due': 12600}
{'invoice_number': None, 'total_due': 180}
```

Results come back in input order. The receipt has no invoice number, so that field is None. Up to 32 documents run at once (`max_workers`). Every document shares the start of its prompt (fdem's instructions, and on fdem-4b also your field list), so fdem sends that start once and the vLLM server reuses it. With fdem-4b on one RTX 5090, `extract_many` read 27.5 receipts per second this way instead of 20.4. The chart compares the vLLM server alone, with and without the cache, for fdem and NuExtract3. How it works: [docs/api.md](docs/api.md#faster-repeated-requests); all numbers: [docs/results.md](docs/results.md#one-field-list-over-many-documents).

![Documents per second on 30 receipts as text with one field list, one RTX 5090: fdem-9b 6.7 without the cache and 12.3 with it; fdem-4b 21.7 and 32.3; NuExtract3 27.2 and 31.5](docs/images/cache-speed.svg)

### 6. Page images and PDF pages

```python
from pathlib import Path

fields = {"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}}
photo = extractor.extract(fields=fields, image=Path("receipt.jpg").read_bytes())      # PNG, JPEG or WebP
page = extractor.extract(fields=fields, pdf=Path("invoice.pdf").read_bytes(), page=1)  # one PDF page per request
print(photo["answers"], page["answers"])
```

`receipt.jpg` and `invoice.pdf` stand for your own files. A PDF page is read from its text layer and its rendered image together. PDF input needs Poppler, a PDF toolkit (`apt install poppler-utils` or `brew install poppler`). On an image without text, values cannot be checked against the document text, and `checked` says `unchecked`.

### 7. Fields from a Pydantic model

This needs Pydantic v2, which fdem does not install: `pip install pydantic`.

```python
from datetime import date
from pydantic import BaseModel, Field
from fdem import fields_from_pydantic

class Invoice(BaseModel):
    invoice_number: str
    invoice_date: date
    total_due: float = Field(description="Total amount due")

fields = fields_from_pydantic(Invoice)
print(fields)
```

```text
{'invoice_number': {'type': 'text', 'instructions': ''}, 'invoice_date': {'type': 'date', 'instructions': ''}, 'total_due': {'type': 'number', 'instructions': 'Total amount due'}}
```

`fields_from_json_schema` does the same for a JSON Schema. More recipes, with Chinese documents, tables, receipts and PDF pages: [docs/cookbook.md](docs/cookbook.md).

### Without vLLM

To run the model inside Python, without vLLM: download the model (`hf download davidleitw/fdem-4b --local-dir fdem-4b`), `pip install ".[torch]"`, and use `Extractor.transformers("fdem-4b")` in place of `Extractor.vllm(...)`, or `fdem-serve --model fdem-4b --backend transformers` for the HTTP API. This runs one request at a time.

### llama.cpp, Ollama, LM Studio and MLX

These runtimes (programs that run models locally) serve the GGUF and MLX variants (smaller copies of the weights). Put fdem in front of them as the client (`--backend chat`): fdem builds the trained prompt, sends it to the runtime's OpenAI-compatible `/v1/chat/completions` endpoint, and checks and converts the answer.

```bash
# tokenizer and fdem.json only; fdem needs them to build the prompt
hf download davidleitw/fdem-4b --exclude "*.safetensors" --local-dir fdem-4b

# llama.cpp, Ollama and LM Studio use the GGUF files (not needed for MLX)
hf download davidleitw/fdem-4b-GGUF --local-dir fdem-4b-gguf

# Pick one runtime. Each model server below runs in the foreground: leave it running
# and start fdem-serve in a second terminal once the server is up.

# llama.cpp
llama-server -m fdem-4b-gguf/fdem-4b-Q4_K_M.gguf --mmproj fdem-4b-gguf/mmproj-fdem-4b-bf16.gguf -c 16384 --jinja --port 8080
# in a second terminal, once the server is up:
fdem-serve --model fdem-4b --backend chat --server-kind llama-server --server-url http://127.0.0.1:8080/v1

# or Ollama, with the Ollama app or `ollama serve` running (the Modelfile is in the GGUF repository and in examples/ollama/)
ollama create fdem-4b -f fdem-4b-gguf/Modelfile.fdem-4b
fdem-serve --model fdem-4b --backend chat --server-kind ollama --server-url http://127.0.0.1:11434/v1 --server-model fdem-4b

# or, on a Mac: mlx-vlm 0.7.9
pip install mlx-vlm==0.7.9
python -m mlx_vlm.server --model davidleitw/fdem-4b-MLX-4bit --port 8080
# in a second terminal, once the server is up:
fdem-serve --model fdem-4b --backend chat --server-kind mlx_vlm --server-url http://127.0.0.1:8080/v1

# or LM Studio: load the GGUF and its projector, start the local server, then
fdem-serve --model fdem-4b --backend chat --server-kind lm-studio --server-url http://127.0.0.1:1234/v1
```

Each `fdem-serve` starts the fdem API on port 8000. `--server-model` names the model when the runtime lists more than one. In Python: `Extractor.chat("fdem-4b", server_url="http://127.0.0.1:8080/v1", server_kind="llama-server")`.

The published scores hold only on this path, with fdem as the client. Calling Ollama or llama.cpp directly with your own prompt skips the trained prompt and the answer checks, and its results are not measured. Through llama.cpp, LM Studio or mlx-vlm, a request with no system message gets a default instruction prompt from the models' chat template, and that is not the trained fdem prompt either (the Ollama Modelfiles add no such prompt). Confidence needs the runtime to return token log-probabilities (the model's probability for each word piece). When they are missing (LM Studio, for one), every `confidence` is null, and a `min_confidence` threshold then rejects every filled value. Details per runtime: [docs/cookbook.md](docs/cookbook.md#local-runtimes-through-the-generic-backend) and [docs/api.md](docs/api.md#openai-compatible-chat-servers).

## Models and variants

Both models read text and page images. Field names must be English; documents and answers can be in any language. FP8, GGUF and MLX are smaller copies of the full bf16 weights.

| Repository | Base model | Format | Runtime | Weights | Scores |
|---|---|---|---|---|---|
| [fdem-9b](https://huggingface.co/davidleitw/fdem-9b) | Qwen3.5-9B | bf16 safetensors | vLLM 0.33.0, Transformers | 19.3 GB | [below](#results) |
| [fdem-4b](https://huggingface.co/davidleitw/fdem-4b) | Qwen3.5-4B | bf16 safetensors | vLLM 0.33.0, Transformers | 9.3 GB | [below](#results) |
| [fdem-9b-FP8](https://huggingface.co/davidleitw/fdem-9b-FP8), [fdem-4b-FP8](https://huggingface.co/davidleitw/fdem-4b-FP8) | same | FP8 (llm-compressor FP8_DYNAMIC) | vLLM 0.33.0 | 14.0 GB, 6.8 GB | [docs/results.md](docs/results.md#compressed-variants) |
| [fdem-9b-GGUF](https://huggingface.co/davidleitw/fdem-9b-GGUF), [fdem-4b-GGUF](https://huggingface.co/davidleitw/fdem-4b-GGUF) | same | GGUF Q8_0 and Q4_K_M, BF16 vision projector | llama.cpp, Ollama, LM Studio | Q8_0 9.5 GB, 4.5 GB; Q4_K_M 5.6 GB, 2.7 GB; vision projector 0.92 GB, 0.68 GB | [docs/results.md](docs/results.md#compressed-variants) |
| [fdem-9b-MLX-4bit](https://huggingface.co/davidleitw/fdem-9b-MLX-4bit), [fdem-4b-MLX-4bit](https://huggingface.co/davidleitw/fdem-4b-MLX-4bit), [fdem-4b-MLX-8bit](https://huggingface.co/davidleitw/fdem-4b-MLX-8bit) | same | MLX 4-bit and 8-bit | mlx-vlm on Apple Silicon | 4-bit 6.0 GB, 3.0 GB; 8-bit 5.1 GB | [docs/results.md](docs/results.md#compressed-variants) |

Pick fdem-9b by default. Pick fdem-4b when the 9B does not fit, for Japanese, or for speed: on short documents with one field list it reads 2.6 to 3.1 times as many documents per second (the vLLM server alone with the prompt cache, one RTX 5090: 32 against 12 English receipts per second and 40 against 13 Japanese ones). FP8 runs real FP8 math on Ada, Hopper and Blackwell GPUs; on an A100 vLLM stores the weights in FP8 but computes in 16-bit. Each variant has its own measured scores in [docs/results.md](docs/results.md#compressed-variants); do not assume the bf16 scores for them.

## Results

Every model below answered the same benchmark documents. Filled answers on stated fields that matched neither the expected answer nor a listed alternative were judged by reviewers who did not see which model wrote them. Right, Wrong and Blank count the fields the document states. "Filled empty fields" counts fields the document leaves empty that the model filled anyway. The last column is (Wrong + Filled empty fields) per 100 fields. Every model's numbers on every set, and how each model was run: [docs/results.md](docs/results.md).

**English, held-back half** (343 documents; 2,957 stated fields, 218 empty). Selected rows:

<!-- from: .venv/bin/python benchmark/score.py (section "English"; rows selected and regrouped; last column derived) -->
| Model | Right | Wrong | Blank | Filled empty fields | Documents fully right | Wrong + filled per 100 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 2,900 | 19 | 38 | 8 / 218 | 302 / 343 | **0.85** |
| **fdem-4b** | 2,899 | 30 | 28 | 7 / 218 | 297 / 343 | **1.17** |
| nuextract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 | 1.54 |
| qwen3.5-9b (base model) | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 | 1.67 |
| qwen3.5-4b (base model) | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 | 2.74 |
| llm-jp-4.1-8b (given text) | 2,702 | 131 | 124 | 37 / 218 | 214 / 343 | 5.29 |
| claude-sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 | 0.31 |
| claude-haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 | 0.76 |
| gpt-6-luna | 2,876 | 42 | 39 | 12 / 218 | 275 / 343 | 1.70 |
| gemma-4-31b (given text) | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 | 2.27 |

"Given text": on the 313 page-image rows the model got the OCR text instead of the image. gemma-4-31b ran as Google's quantization-aware Q4_0 GGUF on llama-server; the other local models ran in bfloat16 on vLLM or Transformers.

**Real-usage set** (198 documents; 1,757 stated fields, 389 empty):

<!-- from: .venv/bin/python benchmark/score.py --data benchmark/data/real-usage.jsonl (rows regrouped; last column derived) -->
| Model | Right | Wrong | Blank | Filled empty fields | Documents fully right | Wrong + filled per 100 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 1,604 | 114 | 39 | 21 / 389 | 102 / 198 | **6.29** |
| **fdem-4b** | 1,570 | 121 | 66 | 21 / 389 | 87 / 198 | **6.62** |
| qwen3.5-9b (base model) | 1,633 | 100 | 24 | 67 / 389 | 96 / 198 | 7.78 |
| nuextract3 | 1,580 | 155 | 22 | 77 / 389 | 70 / 198 | 10.81 |
| qwen3.5-4b (base model) | 1,576 | 147 | 34 | 92 / 389 | 68 / 198 | 11.14 |
| clairic-flash (asked fields only) | 1,198 | 134 | 76 | 49 / 309 | 72 / 198 | 10.66 |

clairic-flash is Cloudflare's hosted extraction model. Its field schema cannot express some fields (currency, document type, item tables and others), so on 187 documents it was not asked them, and they are left out of its row. Its row is not directly comparable to the others.

Speed on one RTX 5090 with vLLM 0.33.0, for 200 benchmark documents sent as text, each with its own field list: fdem-4b took a median 0.345 s per document one request at a time and read 11.4 documents per second with 32 requests at once; fdem-9b 0.557 s and 5.6 per second. FP8, GGUF, MLX and how each number was measured: [docs/results.md](docs/results.md#speed). One field list over many documents, with and without the prompt cache: [docs/results.md](docs/results.md#one-field-list-over-many-documents).

## Benchmark

[benchmark/](benchmark/README.md) holds both sets, every model's answers, the reviewers' verdicts and the scorer, so every score above can be recomputed without a GPU:

```bash
python benchmark/score.py                                        # held-back half, 15 models
python benchmark/score.py --data benchmark/data/real-usage.jsonl # real-usage set, 6 models
```

- **Held-back half**: 933 documents (343 English; 270 Traditional Chinese DRCD reading passages; 320 Japanese JaWildText receipts), 313 of them as page images, 15 models.
- **Real-usage set**: 198 documents (140 English, 58 Chinese) of business, legal, government and web text, 25 of them as page images, 6 models. After the set was finalized, 6 expected answers were corrected and 33 fields with two equally defensible answers were left out of scoring; answers on the corrected fields were judged blind again.

fdem was not trained on these documents. The page images ship as a zip on the GitHub release, not in git. Sources, licences and scoring rules: [benchmark/README.md](benchmark/README.md).

## Limitations

What fdem does not do, and what it needs:

- One page per request. Read a multi-page PDF one page at a time (`page`) and merge the pages yourself.
- Up to 20 fields, 200,000 characters of text and 16,384 tokens (prompt plus answer) per request. Field names must be English.
- On page images without text, values cannot be checked against the document (`checked` is `unchecked`).
- `confidence` comes from the model's token probabilities. Use it to sort answers for review; it is not the chance of being right.
- Measured languages are English, Chinese (mostly Traditional) and Japanese (receipts, as text). Other languages are untested.
- Scores hold only for the prompt fdem builds. Calling the weights with another prompt, directly or through Ollama or llama.cpp, is not measured.

## Documentation

- [docs/api.md](docs/api.md): every request and response key, images and PDFs, the Python library, backends, the prompt cache, and model sizes and vLLM settings for smaller GPUs. [docs/openapi.yaml](docs/openapi.yaml) describes the HTTP API.
- [docs/cookbook.md](docs/cookbook.md): short recipes with commands and output.
- [docs/results.md](docs/results.md): all benchmark tables, variants, speed, and how to reproduce them.
- [benchmark/README.md](benchmark/README.md): the benchmark data, scoring, and how to score your own model.
- [CHANGELOG.md](CHANGELOG.md).

## Development

To run the tests:

```bash
pip install -e . pytest
python -m pytest            # no GPU or model weights needed
```

Questions and bug reports: open an [issue](https://github.com/davidleitw/fdem/issues). To have a benchmark document removed, open an issue too.

## Licence

Code and model weights are under Apache-2.0 ([LICENSE](LICENSE)), the licence of the Qwen3.5 base models. The benchmark documents keep their sources' licences, listed in [benchmark/README.md](benchmark/README.md#sources-and-licences).

## Citation

```bibtex
@software{lei2026fdem,
  author  = {Lei, David},
  title   = {{FDEM}: Field-level Data Extraction Model},
  version = {0.1.0},
  year    = {2026},
  url     = {https://github.com/davidleitw/fdem}
}
```

GitHub also reads [CITATION.cff](CITATION.cff).
