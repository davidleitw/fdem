**English** | [中文](cookbook.zh-TW.md)

# Cookbook

Short recipes. Each starts from a running fdem API on port 8000 or the Python library, gives the exact command, and shows the shape of the output. Values depend on the model and the document; the shapes do not. Every key of a response is described in [api.md](api.md).

Start the API with vLLM (Linux, NVIDIA GPU) unless a recipe says otherwise:

```bash
pip install . vllm==0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM on :8091, the fdem API on :8000
# leave it running; once it prints a line starting with ready:, run the recipes in a second terminal
```

## Invoice text with line items

[examples/invoice.json](../examples/invoice.json) asks for four fields and a table of line items.

```bash
./examples/api_request.sh examples/invoice.json
```

Expected `answers`:

```json
{"invoice_number": "INV-1042", "company": "Acme Trading Ltd.", "invoice_date": "2026-04-17", "total_due": 3480,
 "items": [{"description": "Blue notebooks", "amount": 1200}, {"description": "Thermal paper rolls", "amount": 2280}]}
```

The response also has `null_reasons`, `confidence`, `spans`, `unresolved`, `inferred`, `dropped`, `checked`, `model` and `usage`.

## Chinese notice with a time and a duration

[examples/notice.json](../examples/notice.json) is a Chinese notice. 晚上8點 (8 pm) becomes a 24-hour time, and 2小時 (2 hours) becomes a number because the field asks for hours.

```bash
./examples/api_request.sh examples/notice.json
```

Expected `answers`: `{"work_date": "2026-11-12", "start_time": "20:00", "duration": 2}`.

## Receipt photo

Send the image alone; fdem reads the page. Through the library ([examples/library_example.py](../examples/library_example.py)), with a JSON file that holds only `fields`:

```bash
cat > receipt_fields.json <<'EOF'
{"fields": {"merchant": {"type": "text"}, "date": {"type": "date"}, "total": {"type": "number"},
            "currency": {"type": "text", "instructions": "ISO 4217 code"}}}
EOF
MODEL_DIR=fdem-9b python examples/library_example.py receipt_fields.json --image receipt.jpg
```

Output shape:

```json
{"answers": {"merchant": "...", "date": "YYYY-MM-DD", "total": 12.5, "currency": null},
 "null_reasons": {"currency": "not_stated"},
 "confidence": {"merchant": 0.99, "date": 0.98, "total": 0.97, "currency": 0.95},
 "checked": {"merchant": "unchecked", "date": "unchecked", "total": "unchecked", "currency": "unchecked"}}
```

If you have OCR text for the page, send it in `state` along with the image, and fdem checks the values against that text. With the image alone, `checked` is `unchecked` and there are no `spans`.

## One PDF page

`pdf` takes the file in base64 and `page` the 1-based page number. `mode` is `text` (the PDF's text layer), `image` (the rendered page) or `image_text` (both, the default). The server needs Poppler (`apt install poppler-utils`).

```bash
python3 - <<'EOF' > pdf_request.json
import base64, json
print(json.dumps({
    "pdf": base64.b64encode(open("statement.pdf", "rb").read()).decode(),
    "page": 2,
    "fields": {"account_number": {"type": "text"}, "closing_balance": {"type": "number"},
               "statement_date": {"type": "date"}},
}))
EOF
./examples/api_request.sh pdf_request.json
```

The response carries the page text it used in `state`, and `spans` are offsets into that text. Send a multi-page document one page per request and merge the results.

## Many documents with one field list

`extract_many` runs one field list over many documents and returns results in input order. A document that fails comes back as an exception in its slot instead of stopping the batch.

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")
fields = {"seller": {"type": "text"}, "total": {"type": "number"}}
documents = ["Seller: Acme. Total: 40 USD", {"image": Path("receipt.jpg").read_bytes()}]
for result in extractor.extract_many(fields, documents):
    print(result if isinstance(result, Exception) else result["answers"])
```

Output shape: one `{"seller": ..., "total": ...}` per document. With vLLM, fdem sends the shared start of the prompt once, and every document reuses it: on 30 receipts as text, the vLLM server alone read 1.5 times (fdem-4b) and 1.8 times (fdem-9b) as many documents per second ([how it works](api.md#faster-repeated-requests), [numbers](results.md#one-field-list-over-many-documents)).

## Fields from a JSON Schema or a Pydantic model

```python
from datetime import date
from pydantic import BaseModel
from fdem import fields_from_json_schema, fields_from_pydantic

fields = fields_from_json_schema({
    "type": "object",
    "properties": {
        "invoice_date": {"type": "string", "format": "date", "description": "Date issued"},
        "total_due": {"type": "number", "description": "Total amount due"},
    },
})
# {"invoice_date": {"type": "date", "instructions": "Date issued"},
#  "total_due": {"type": "number", "instructions": "Total amount due"}}

class Invoice(BaseModel):
    invoice_number: str
    invoice_date: date
    total_due: float

fields = fields_from_pydantic(Invoice)
# {"invoice_number": {"type": "text", "instructions": ""}, "invoice_date": {"type": "date", "instructions": ""},
#  "total_due": {"type": "number", "instructions": ""}}
```

Arrays of flat objects become tables. Nullable fields such as `Optional[X]` and `X | None` map like `X`. Booleans, enums, other unions and nested objects raise a `ValueError` naming the property. Pydantic is optional.

## HTTP and the OpenAPI description

[openapi.yaml](openapi.yaml) describes `POST /v1/extract` and `GET /v1/health`, with limits and error codes. Load it into any OpenAPI tool to generate a client.

```bash
curl -s localhost:8000/v1/health
```

The health response says whether the model server is ready and which prompt version is in use. Errors come back as JSON with a code and a message, for example for a field type fdem does not know.

## Node.js

[examples/extract.mjs](../examples/extract.mjs) uses only Node.js 18+ and `fetch`. It sends the invoice text from `invoice.json`, then the same fields with a page image.

```bash
node examples/extract.mjs invoice.png
```

It prints two lines of `answers`; the first is the one under "Invoice text with line items". `API_URL` overrides `http://127.0.0.1:8000`.

## Local runtimes through the generic backend

llama.cpp, Ollama, LM Studio and mlx-vlm serve the GGUF and MLX variants through an OpenAI-compatible `/v1/chat/completions` endpoint. fdem's chat backend (`--backend chat`) sits in front as the client: it builds the trained prompt, checks its length with the local tokenizer, sends it with temperature 0 and thinking turned off, and checks and converts the answer. The published scores hold only on this path. fdem needs the model's tokenizer and `fdem.json` locally; download them from the bf16 repository without the weights:

```bash
hf download davidleitw/fdem-4b --exclude "*.safetensors" --local-dir fdem-4b
```

`--server-kind` tells fdem which runtime it talks to, so it can send that runtime's switch for turning thinking off: `llama-server`, `ollama`, `mlx_vlm`, `lm-studio`, or `chat` for any other OpenAI-compatible server. `--server-model` names the served model when the runtime lists more than one in `/v1/models`.

**llama.cpp** (`llama-server`, CPU or GPU):

```bash
hf download davidleitw/fdem-4b-GGUF --local-dir fdem-4b-gguf
llama-server -m fdem-4b-gguf/fdem-4b-Q4_K_M.gguf --mmproj fdem-4b-gguf/mmproj-fdem-4b-bf16.gguf \
  -c 16384 --jinja --port 8080
# in a second terminal, once the server is up:
fdem-serve --model fdem-4b --backend chat --server-kind llama-server --server-url http://127.0.0.1:8080/v1
```

Use `fdem-4b-Q8_0.gguf` instead for the 8-bit file; for the 9B, replace `4b` with `9b` everywhere.

**Ollama**, with the Q4_K_M Modelfile (in the GGUF repository, and in `examples/ollama/` as `Modelfile.fdem-4b` and `Modelfile.fdem-9b`), with the Ollama app or `ollama serve` running:

```bash
ollama create fdem-4b -f fdem-4b-gguf/Modelfile.fdem-4b
fdem-serve --model fdem-4b --backend chat --server-kind ollama --server-url http://127.0.0.1:11434/v1 --server-model fdem-4b
```

Page images work through Ollama: in the release smoke test (Ollama 0.40.18, Q4_K_M, 50 held-back rows), both models answered all 25 page-image rows. How often the answers matched llama-server's: [results.md](results.md#ollama).

**LM Studio**: load the GGUF and its vision projector, start the local server (port 1234), then:

```bash
fdem-serve --model fdem-4b --backend chat --server-kind lm-studio --server-url http://127.0.0.1:1234/v1
```

In every case the fdem API listens on port 8000 and takes the same requests as above. In Python:

```python
from fdem import Extractor

extractor = Extractor.chat("fdem-4b", server_url="http://127.0.0.1:8080/v1", server_kind="llama-server")
# Ollama: Extractor.chat("fdem-4b", server_url="http://127.0.0.1:11434/v1", model_id="fdem-4b", server_kind="ollama")
```

Confidence is read only when the runtime returns per-token log-probabilities that line up with the local tokenizer. LM Studio's chat endpoint does not return them; Ollama's may. Without them every field's `confidence` is null, and a `min_confidence` threshold then rejects every filled value, so leave `min_confidence` unset on such runtimes. Details: [api.md](api.md#openai-compatible-chat-servers).

## Mac with MLX

On Apple Silicon, mlx-vlm serves the MLX variants (`fdem-4b-MLX-4bit`, `fdem-4b-MLX-8bit`, `fdem-9b-MLX-4bit`). Measured memory use per variant is in [results.md](results.md#speed).

```bash
pip install mlx-vlm==0.7.9
hf download davidleitw/fdem-4b --exclude "*.safetensors" --local-dir fdem-4b
python -m mlx_vlm.server --model davidleitw/fdem-4b-MLX-4bit --port 8080
# in a second terminal, once the server is up:
fdem-serve --model fdem-4b --backend chat --server-kind mlx_vlm --server-url http://127.0.0.1:8080/v1
```

Leave `mlx_vlm.server`'s `--enable-thinking` off. Then send requests to port 8000 as in the recipes above. The MLX variants have their own scores in [results.md](results.md#compressed-variants).
