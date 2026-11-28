<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png">
  <img alt="FDEM: read the page, fill what's there, say what isn't" src="docs/images/banner-light.png">
</picture>

**fdem (Field-level Data Extraction Model)** fills a list of fields from one document: text, a page image or one PDF page. It returns one typed value per field. When the document does not state a field, the value is null and the response gives the reason. Each value also comes with where it appears in the text and a confidence score. There are two models, fdem-4b and fdem-9b, fine-tuned from Qwen3.5-4B and Qwen3.5-9B, plus a Python package that builds the prompt the models were trained on and checks their answers.

Models: [fdem-4b](https://huggingface.co/davidleitw/fdem-4b), [fdem-9b](https://huggingface.co/davidleitw/fdem-9b). Benchmark: [fdem-benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark). [中文說明](README.zh-TW.md)

<!-- video: the launch video is being redone; add its link here -->

![How a request flows through fdem](docs/images/flow.svg)

## What it does well, and where it is weaker

Numbers come from the two benchmark sets described below: the held-back half (933 documents kept out of training, 343 of them English) and the real-usage set (198 business, legal, government and web documents). "Open models" means the open-weight models of 9B parameters or less that we ran on the same documents.

Where it does well:

- **It leaves fields empty when the document does not state them.** Fields the document leaves empty that a model filled anyway: on the English held-back documents, 8 (fdem-9b) and 6 (fdem-4b) of 218, against 19 to 119 for the open models. On the real-usage set, 21 and 20 of 390, against 67 to 92. On Japanese receipts, 7 and 8 of 156, against 38 to 107 (LFM2 1.2B Extract fills 5, but leaves 1,061 of the 1,077 stated fields blank).
- **Fewest wrong or invented values among the open models.** Wrong answers plus filled empty fields, per 100 fields: on the English held-back documents fdem-9b 0.82 and fdem-4b 1.17, then NuExtract3 1.54 and the base Qwen3.5-9B 1.67. On the real-usage set fdem-9b 6.36 and fdem-4b 6.77, then the base Qwen3.5-9B 7.98. Claude Sonnet (0.31) and Claude Haiku (0.76) are lower on the English held-back documents.
- **Fast on batches with one field list.** fdem sends the shared start of the prompt once, and the vLLM server reuses it for every document. On 30 receipts as text, one RTX 5090, the vLLM server alone without and with the prompt cache: fdem-4b 21.7 → 32.3 documents per second, fdem-9b 6.7 → 12.3. NuExtract3 under the same setup goes from 27.2 to 31.5, so fdem-4b ends up as fast even though its prompt is 1.5 times as long.
- **Answers you can check.** The API returns each text value's character offsets in the document, a reason for each null, and a confidence score. A value that does not appear in the document text is removed and listed under `dropped`.

Where it is weaker:

- **It answers fewer stated fields than its base model.** The untrained Qwen3.5-9B gets more stated fields right (English held-back 2,915 against 2,901 for fdem-9b; real-usage 1,636 against 1,608) and, on the real-usage set, has fewer wrong answers (105 against 116). fdem leaves more fields blank and fills far fewer empty ones.
- **Real documents are harder than the held-back half.** On the real-usage set fdem-9b gets 91.1% of the stated fields right and 6.6% wrong.
- **Japanese with fdem-9b.** On Japanese receipts fdem-9b gets 48 of 1,077 stated fields wrong, more than NuExtract3 (32), Gemma 4 E4B (32) and LLM-jp-4.1 8B (36). fdem-4b gets 25 wrong. The untrained Qwen3.5-9B also gets 51 wrong there.
- **Chinese reading questions.** On DRCD fdem-9b gets 917 of 948 right: the most among the open models, fewer than Gemma 4 31B (934), the Clairic preview (931), Claude Sonnet (927) and GPT-6 Luna (926).

## Quick start

You need Python 3.12 or later. The PyPI name is not chosen yet, so install from the repository:

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install .
```

### 1. Start the model

On Linux with an NVIDIA GPU, run the model with vLLM (fdem-9b's weights alone are 19.3 GB; for a smaller card see [GPU](docs/api.md#gpu)):

```bash
pip install . vllm==0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM on :8091, the fdem API on :8000
```

When it prints a line starting with `ready:`, leave it running and use a second terminal in the same folder for the steps below. No NVIDIA GPU: see [without vLLM](#without-vllm) and [llama.cpp, Ollama, LM Studio and MLX](#llamacpp-ollama-lm-studio-and-mlx).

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

The invoice gives no due date, so `due_date` is None and `null_reasons` says why. `NT$3,480` became the number 3480. The result also holds `spans` (where each value is in the text) and `confidence`; every key is in [docs/api.md](docs/api.md#response).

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
| `time` | `HH:MM`, 24-hour | `{"type": "time"}` |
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

Results come back in input order. The receipt has no invoice number, so that field is None. Up to 32 documents run at once (`max_workers`). Every document shares the start of its prompt (fdem's instructions, and on fdem-4b also your field list), so fdem sends that start once and the vLLM server reuses it. With fdem-4b on one RTX 5090, `extract_many` read 27 receipts per second this way instead of 20. The chart compares the vLLM server alone, with and without the cache, for fdem and NuExtract3. How it works: [docs/api.md](docs/api.md#faster-repeated-requests); all numbers: [docs/results.md](docs/results.md#one-field-list-over-many-documents).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/cache-speed-dark.svg">
  <img alt="Documents per second on 30 receipts as text with one field list, one RTX 5090: fdem-9b 6.7 without the cache and 12.3 with it; fdem-4b 21.7 and 32.3; NuExtract3 27.2 and 31.5" src="docs/images/cache-speed-light.svg" width="720">
</picture>

### 6. Page images and PDF pages

```python
from pathlib import Path

fields = {"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}}
photo = extractor.extract(fields=fields, image=Path("receipt.jpg").read_bytes())      # PNG, JPEG or WebP
page = extractor.extract(fields=fields, pdf=Path("invoice.pdf").read_bytes(), page=1)  # one PDF page per request
print(photo["answers"], page["answers"])
```

`receipt.jpg` and `invoice.pdf` stand for your own files. A PDF page is read from its text layer and its rendered image together. PDF input needs Poppler (`apt install poppler-utils` or `brew install poppler`). On an image without text, values cannot be checked against the document text, and `checked` says `unchecked`.

### 7. Fields from a Pydantic model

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

Download the model (`hf download davidleitw/fdem-4b --local-dir fdem-4b`), `pip install ".[torch]"`, and use `Extractor.transformers("fdem-4b")` in place of `Extractor.vllm(...)`, or `fdem-serve --model fdem-4b --backend transformers` for the HTTP API. The model then runs inside Python, one request at a time: fdem-4b took a median 5 s per benchmark page image on an RTX 5090.

### llama.cpp, Ollama, LM Studio and MLX

These runtimes serve the GGUF and MLX variants. Put fdem in front of them as the client (`--backend chat`): fdem builds the trained prompt, sends it to the runtime's OpenAI-compatible `/v1/chat/completions` endpoint, and checks and converts the answer.

```bash
# tokenizer and fdem.json only; fdem needs them to build the prompt
hf download davidleitw/fdem-4b --exclude "*.safetensors" --local-dir fdem-4b

# llama.cpp
hf download davidleitw/fdem-4b-GGUF --local-dir fdem-4b-gguf
llama-server -m fdem-4b-gguf/fdem-4b-Q4_K_M.gguf --mmproj fdem-4b-gguf/mmproj-fdem-4b-bf16.gguf -c 16384 --jinja --port 8080
fdem-serve --model fdem-4b --backend chat --server-kind llama-server --server-url http://127.0.0.1:8080/v1

# Ollama (the Modelfile is in the GGUF repository and in examples/ollama/)
ollama create fdem-4b -f fdem-4b-gguf/Modelfile.fdem-4b
fdem-serve --model fdem-4b --backend chat --server-kind ollama --server-url http://127.0.0.1:11434/v1 --server-model fdem-4b

# Mac: mlx-vlm 0.7.9
python -m mlx_vlm.server --model davidleitw/fdem-4b-MLX-4bit --port 8080
fdem-serve --model fdem-4b --backend chat --server-kind mlx_vlm --server-url http://127.0.0.1:8080/v1

# LM Studio: load the GGUF and its projector, start the local server, then
fdem-serve --model fdem-4b --backend chat --server-kind lm-studio --server-url http://127.0.0.1:1234/v1
```

Each `fdem-serve` starts the fdem API on port 8000. `--server-model` names the model when the runtime lists more than one. In Python: `Extractor.chat("fdem-4b", server_url="http://127.0.0.1:8080/v1", server_kind="llama-server")`.

The published scores carry over only on this path, with fdem as the client. Calling Ollama or llama.cpp directly with your own prompt skips the trained prompt and the answer checks, and its results are not measured. Confidence needs per-token log-probabilities from the runtime; when they are missing (LM Studio, for one), every `confidence` is null, and a `min_confidence` threshold then rejects every filled value. Details per runtime: [docs/cookbook.md](docs/cookbook.md#local-runtimes-through-the-generic-backend) and [docs/api.md](docs/api.md#openai-compatible-chat-servers).

## Models and variants

Both models read text and page images. Field names must be English; documents and answers can be in any language.

| Repository | Base model | Format | Runtime | Weights | Scores |
|---|---|---|---|---|---|
| [fdem-9b](https://huggingface.co/davidleitw/fdem-9b) | Qwen3.5-9B | bf16 safetensors | vLLM 0.33.0, Transformers | 19.3 GB | [below](#results) |
| [fdem-4b](https://huggingface.co/davidleitw/fdem-4b) | Qwen3.5-4B | bf16 safetensors | vLLM 0.33.0, Transformers | 9.3 GB | [below](#results) |
| [fdem-9b-FP8](https://huggingface.co/davidleitw/fdem-9b-FP8), [fdem-4b-FP8](https://huggingface.co/davidleitw/fdem-4b-FP8) | same | FP8 (llm-compressor FP8_DYNAMIC) | vLLM 0.33.0 | pending | pending |
| [fdem-9b-GGUF](https://huggingface.co/davidleitw/fdem-9b-GGUF), [fdem-4b-GGUF](https://huggingface.co/davidleitw/fdem-4b-GGUF) | same | GGUF Q8_0 and Q4_K_M, BF16 vision projector | llama.cpp, Ollama, LM Studio | pending | pending |
| [fdem-9b-MLX-4bit](https://huggingface.co/davidleitw/fdem-9b-MLX-4bit), [fdem-4b-MLX-4bit](https://huggingface.co/davidleitw/fdem-4b-MLX-4bit), [fdem-4b-MLX-8bit](https://huggingface.co/davidleitw/fdem-4b-MLX-8bit) | same | MLX 4-bit and 8-bit | mlx-vlm on Apple Silicon | pending | pending |

<!-- pending: release run -->

Pick fdem-9b by default. Pick fdem-4b when the 9B does not fit, for Japanese, or for speed: on short documents with one field list it reads 2.6 to 3.1 times as many documents per second (the vLLM server alone with the prompt cache, one RTX 5090: 32 against 12 English receipts per second and 40 against 13 Japanese ones). FP8 runs real FP8 math on Ada, Hopper and Blackwell GPUs; on an A100 vLLM stores the weights in FP8 but computes in 16-bit. Each variant has its own measured scores in [docs/results.md](docs/results.md#compressed-variants); do not assume the bf16 scores for them.

## Results

Every model answered the same documents. Answers that did not match the expected answer were judged by reviewers who did not see which model wrote them. Right, Wrong and Blank count the fields the document states. "Filled empty fields" counts fields the document leaves empty that the model filled anyway. The last column is (Wrong + Filled empty fields) per 100 fields. Full tables, Chinese and Japanese, and how each model was run: [docs/results.md](docs/results.md).

**English, held-back half** (343 documents; 2,957 stated fields, 218 empty). Selected rows:

<!-- from: .venv/bin/python benchmark/score.py (section "English"; rows selected and regrouped; last column derived) -->
| Model | Right | Wrong | Blank | Filled empty fields | Documents fully right | Wrong + filled per 100 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 2,901 | 18 | 38 | 8 / 218 | 303 / 343 | **0.82** |
| **fdem-4b** | 2,896 | 31 | 30 | 6 / 218 | 296 / 343 | **1.17** |
| nuextract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 | 1.54 |
| qwen3.5-9b (base model) | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 | 1.67 |
| qwen3.5-4b (base model) | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 | 2.74 |
| llm-jp-4.1-8b | 2,702 | 131 | 124 | 37 / 218 | 214 / 343 | 5.29 |
| claude-sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 | 0.31 |
| claude-haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 | 0.76 |
| gpt-6-luna | 2,876 | 42 | 39 | 12 / 218 | 275 / 343 | 1.70 |
| gemma-4-31b (given text) | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 | 2.27 |

**Real-usage set** (198 documents; 1,765 stated fields, 390 empty):

<!-- from: .venv/bin/python benchmark/score.py --data benchmark/data/real-usage.jsonl (rows regrouped; last column derived) -->
| Model | Right | Wrong | Blank | Filled empty fields | Documents fully right | Wrong + filled per 100 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 1,608 | 116 | 41 | 21 / 390 | 100 / 198 | **6.36** |
| **fdem-4b** | 1,578 | 126 | 61 | 20 / 390 | 86 / 198 | **6.77** |
| qwen3.5-9b (base model) | 1,636 | 105 | 24 | 67 / 390 | 93 / 198 | 7.98 |
| nuextract3 | 1,583 | 160 | 22 | 77 / 390 | 68 / 198 | 11.00 |
| qwen3.5-4b (base model) | 1,577 | 152 | 36 | 92 / 390 | 66 / 198 | 11.32 |
| clairic-flash (142 of 198 documents) | 882 | 79 | 47 | 25 / 203 | 60 / 142 | 8.59 |

clairic-flash, Cloudflare's hosted extraction model, has answered 142 of the 198 documents so far, and its row counts only those. Its field schema cannot express some fields (currency, document type, item tables and others), so on 133 documents it was not asked them and they are left out of its row; it is not directly comparable to the other rows.

Speed, with hardware and runtime: <!-- pending: release run --> pending (release run on one GPU with vLLM 0.33.0; see [docs/results.md](docs/results.md#speed)). One field list over many documents, with and without the prompt cache: [docs/results.md](docs/results.md#one-field-list-over-many-documents).

## Benchmark

[benchmark/](benchmark/README.md) holds both sets, every model's answers, the reviewers' verdicts and the scorer, so every number above can be recomputed without a GPU:

```bash
python benchmark/score.py                                        # held-back half, 15 models
python benchmark/score.py --data benchmark/data/real-usage.jsonl # real-usage set, 6 models
```

- **Held-back half**: 933 documents (343 English; 270 Traditional Chinese DRCD passages; 320 Japanese JaWildText receipts), 313 of them as page images, 15 models.
- **Real-usage set**: 198 documents (140 English, 58 Chinese) of business, legal, government and web text, 25 of them as page images, 6 models. 32 expected answers were corrected after the set was frozen, and the changed cells were judged blind again.

No model was trained on these documents. The page images ship as a zip on the GitHub release, not in git. Sources, licences and scoring rules: [benchmark/README.md](benchmark/README.md).

## Limitations

- One page per request. A multi-page PDF is read one page at a time (`page`); merging pages is up to you.
- Up to 20 fields, 200,000 characters of text and 16,384 tokens (prompt plus answer) per request. Field names must be English.
- On page images without text, values cannot be checked against the document (`checked` is `unchecked`). Most wrong answers on page images that we checked were reading slips: one character wrong or missing in a name or code.
- Long text values (a clause, an address with notes) are sometimes cut short. Fields that need counting (number of items, words) are often left blank.
- `confidence` is read from the model's token probabilities. Use it to sort answers for review; it is not the chance of being right.
- Measured languages are English, Traditional Chinese (passages) and Japanese (receipts, as text). Other languages are untested.
- Scores hold for the prompt fdem builds. Calling the weights with another prompt, directly or through Ollama or llama.cpp, is not measured.

## Documentation

- [docs/api.md](docs/api.md): every request and response key, images and PDFs, the Python library, backends, and the prompt cache. [docs/openapi.yaml](docs/openapi.yaml) describes the HTTP API.
- [docs/cookbook.md](docs/cookbook.md): short recipes with commands and output.
- [docs/results.md](docs/results.md): all benchmark tables, variants, speed, and how to reproduce them.
- [benchmark/README.md](benchmark/README.md): the benchmark data, scoring, and how to score your own model.
- [docs/roadmap.md](docs/roadmap.md): what v0.1.0 includes and what it leaves out.
- [CHANGELOG.md](CHANGELOG.md).

## Development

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
