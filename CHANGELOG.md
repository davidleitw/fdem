# Changelog

## 0.1.0 (unreleased)
<!-- pending: release date -->

First public release.

### Models

- **fdem-9b**: Qwen3.5-9B fine-tune, prompt `general-v7-en` (document, then fields). Merged bf16 weights, 19.3 GB.
- **fdem-4b**: Qwen3.5-4B fine-tune, prompt `general-v8-en` with the type contract (fields, then document). Merged bf16 weights, 9.3 GB.
- Each model folder carries `fdem.json`, which names its prompt version; the package reads it.

### Variants, each with its own measured scores

- FP8 checkpoints for vLLM: `fdem-9b-FP8`, `fdem-4b-FP8` (llm-compressor FP8_DYNAMIC).
- GGUF Q8_0 and Q4_K_M with a BF16 vision projector for llama.cpp: `fdem-9b-GGUF`, `fdem-4b-GGUF`. Ollama Modelfiles in `examples/ollama/`, smoke-tested against llama-server.
- MLX for Apple Silicon through mlx-vlm: `fdem-9b-MLX-4bit`, `fdem-4b-MLX-4bit`, `fdem-4b-MLX-8bit`.

### Package

- `Extractor` with three backends: vLLM, Transformers (in-process, one request at a time), and a generic OpenAI-compatible chat backend for llama-server, Ollama, LM Studio and mlx-vlm. fdem builds the trained prompt and checks the answers on every backend.
- `extract_many(fields, documents)`: one field list over many documents, in input order, with per-document errors; with vLLM up to 32 at once by default.
- Prompt-cache priming with vLLM: the first text request with a new field list sends the shared start of its prompt alone (1 output token), so later requests with that field list reuse it, through `extract()`, `extract_many()` and the HTTP API. `examples/serve_vllm.sh` adds the two vLLM flags this needs (`--prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint`). On 30 receipts as text on one RTX 5090, the vLLM server alone without and with the cache: fdem-4b 21.7 → 32.3 documents per second, fdem-9b 6.7 → 12.3.
- `fields_from_json_schema` and `fields_from_pydantic`: build a field list from a JSON Schema or a Pydantic v2 model, including nullable fields.
- Public API type hints with a `py.typed` marker.
- HTTP server `fdem-serve` with `POST /v1/extract` and `GET /v1/health`, described in `docs/openapi.yaml`. Inputs: text, a page image, or one PDF page (text layer, rendered image, or both).
- Each answer comes with character offsets in the text, a reason for each null, and a confidence score.
- Answer parsing reads a field name that lost its closing quote.

### Benchmark

- Held-back half: 933 documents (English, Traditional Chinese DRCD, Japanese JaWildText), 313 as page images, answers of 15 models.
- Real-usage set: 198 business, legal, government and web documents in English and Chinese, 25 as page images, answers of 6 models, 32 gold fixes with a blind review of the changed cells.
- The scorer reads `skipped_fields` (fields a model was not asked) and counts a fill of an empty field as kept empty when its verdict is `gold_questionable`.
- Page images (622) ship as `fdem-benchmark-images.zip` on the GitHub release, with checksums in `benchmark/images.sha256`.

### Examples and docs

- `examples/`: request files, a shell client, a Python library example, a Node.js `fetch` client, the vLLM launch script, Ollama Modelfiles.
- `docs/cookbook.md`, `docs/results.md` with per-variant scores and speed, `benchmark/README.md`, `CITATION.cff`.
- `benchmark/speed/cache-20261128.json`: the prompt-cache measurements (144 cells: four models, four batches, cache settings and ways of sending), `benchmark/speed/library-cache-20261128.json` (the two text receipt batches through fdem's own client, fdem-4b and fdem-9b), and `benchmark/speed/plot_cache.py`, which draws the README chart from `cache-20261128.json`.

### Known limits

- One page per request; whole-PDF extraction is not included.
- More stated fields left blank than the base Qwen3.5-9B; fdem-9b makes more wrong answers on Japanese receipts than fdem-4b.
- Scores hold only with fdem as the client. Calling the weights with another prompt is not measured.
