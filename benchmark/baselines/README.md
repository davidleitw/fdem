**English** | [中文](README.zh-TW.md)

# Baseline runners

These scripts rerun every comparison model in `benchmark/answers/` the way it was run for the published scores. Each one reads the public rows (`benchmark/data/*.jsonl`, images under `benchmark/images/`) and writes an answers file that `benchmark/score.py` scores directly. The fdem models have their own runner, `benchmark/run.py`.

They reproduce the original requests and the original output parsing. Where the original runs had quirks, the scripts keep them, and this page lists them.

## Summary

| Model | Engine | Input on image rows | Prompt | Decoding | Repeatable |
|---|---|---|---|---|---|
| `qwen3.5-4b`, `qwen3.5-9b` | vLLM 0.33.0 | page image | fdem-9b's (`general-v7-en`) | greedy | yes, up to batching effects |
| `nuextract3` | vLLM 0.33.0 (English), Transformers (Chinese, Japanese) | page image | maker's template | temperature 0.2 | English: seeded. Chinese, Japanese: no seed |
| `gemma-4-e4b` | vLLM 0.33.0 (English), Transformers (Chinese, Japanese) | page image, placed before the text | `general-v7-en` | greedy | yes, up to batching effects |
| `gemma-4-31b` | llama.cpp `llama-server`, Q4_0 GGUF | OCR text | `general-v7-en` | greedy | yes, up to batching effects |
| `llm-jp-4.1-8b` | Transformers | OCR text | `general-v7-en`, reasoning low | greedy, 4,096 tokens | yes, up to batching effects |
| `granite-4.2-8b` | Transformers | OCR text | `general-v7-en` | greedy | yes, up to batching effects |
| `lfm2-1.2b-extract` | Transformers | OCR text | maker's system prompt | greedy | yes, up to batching effects |
| `gliner2.5-multi` | gliner2 | OCR text | field labels | span scores | yes |
| `clairic` | Cloudflare Workers AI API | OCR text | the API's field schema | provider's | no |
| `claude-haiku`, `claude-sonnet` | Anthropic Messages API | page image | `general-v7-en` | provider defaults | no |
| `gpt-6-luna` | OpenAI Chat Completions API | page image | `general-v7-en` | provider defaults | no |

"Image rows" are the 313 held-back documents with a page image (receipts, extractbench, forms, varex). Every model got the text on text rows (companies-house, drcd, jawildtext). "OCR text" means the model got the row's `state` instead of the image; those models are compared on text, not on the page.

All local runs used one NVIDIA RTX 5090 (32 GB) and Python 3.12.

## Files

| File | What it does |
|---|---|
| `run_server.py` | Models behind an OpenAI-compatible server: the Qwen bases, NuExtract3 and Gemma 4 E4B on vLLM, Gemma 4 31B on llama-server. |
| `run_transformers.py` | Models run in-process with Transformers: llm-jp, Granite, LFM2, and NuExtract3 and Gemma 4 E4B for Chinese and Japanese. |
| `run_gliner.py` | GLiNER2.5-multi. |
| `run_hosted.py` | Claude Haiku, Claude Sonnet, GPT-6 Luna and Clairic over HTTP. |
| `common.py` | Pinned model revisions, row reading, output parsing and the answer line, shared by the runners. |

The prompts come from the `fdem` package (`fdem.extract`: the `general-v7-en` prompt, `neutralize`, `build_messages`, `build_image_messages`, `parse_answer`), so the prompt text is exactly the one fdem-9b uses.

## Setup

Run everything from the repository root.

```bash
pip install -e .                                   # fdem itself: prompts and the parser
cd benchmark && curl -LO https://github.com/davidleitw/fdem/releases/download/v0.1.0/fdem-benchmark-images.zip \
  && unzip -q fdem-benchmark-images.zip && cd ..   # page images, only for runs that send images
EN=receipts,extractbench,forms,varex,companies-house
```

Engines, each in its own environment if you like:

- vLLM: `pip install vllm==0.33.0`. The servers ran with `VLLM_USE_FLASHINFER_SAMPLER=0`.
- Transformers: `pip install torch==2.14.1 transformers==5.20.2 accelerate==1.15.0`. These are the versions in the lock file of the environment the runs used; the runs themselves did not record them.
- llama.cpp: tag `v0.9.0`, built with `cmake -S . -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=120 -DLLAMA_CURL=OFF && cmake --build build --target llama-server`.
- GLiNER: `pip install "gliner2[local]==2.1.0"` in a separate environment. That environment does not need fdem installed; run with `PYTHONPATH=.` from the repository root instead.

## Output

Each line is `{"id", "answers", "raw"}`:

- `answers` holds one value per gold field. An empty string or empty list is written as null, as in the published files.
- `raw` is the model's output before any parsing: the response text, the full decoded text for llm-jp, the span list for GLiNER, and the API's answer object for Clairic. `score.py` ignores it.
- A line with `error` is a document whose generation failed for good (Transformers only); its answers are all null.

Every runner skips documents already in the output file. A server or API request that fails is not written, and the runner exits with status 1; run the same command again to retry those documents. `score.py` silently leaves out documents with no line, so check that the file has 933 lines before you score it.

```bash
wc -l qwen3.5-9b.jsonl                 # 933
python benchmark/score.py qwen3.5-9b.jsonl
```

## What the runners do the same for every model

- Fields are sent as `json.dumps(fields, ensure_ascii=False)`, in row order.
- No resizing or truncation of images or text.
- Text parsing ends in `fdem.extract.parse_answer`. Output that is not a JSON object gives all null. A missing or mistyped field is null.
- No source check (the API's `ground` step) is applied to any model.

## Models

### qwen3.5-4b, qwen3.5-9b

The base models fdem was fine-tuned from, asked with fdem-9b's prompt.

- Model: `Qwen/Qwen3.5-4B` at `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`; `Qwen/Qwen3.5-9B` at `c202236235762e1c871ad0ccb60c8ee5ba337b9a`.
- Engine: vLLM 0.33.0, 16 requests in flight.
- Input: the page image alone on image rows, the text on text rows.
- Prompt: system = the `general-v7-en` system prompt. Text rows: user = `"Material:\n{text}\n\nfields:\n{fields}"`, where only the text passes through `neutralize`. Image rows: `build_image_messages` with no text: `[text "Material:\n", image, text "\n\nfields:\n{fields}"]`.
- Decoding: temperature 0, at most 1,024 new tokens, `chat_template_kwargs {"enable_thinking": false}`, `skip_special_tokens`. The runs also asked for `logprobs` (top 20) for analysis; that does not change the answer. No seed, no guided JSON.
- Parsing: `parse_answer` on the raw text. No fence or think-block removal: a fenced answer is not JSON and counts as all null, as in the published runs.
- Run: English 2026-11-15, Chinese and Japanese 2026-11-16.

```bash
MODEL=$(hf download Qwen/Qwen3.5-9B --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a)   # prints the local folder
VLLM_USE_FLASHINFER_SAMPLER=0 vllm serve $MODEL --served-model-name base-9b --host 127.0.0.1 --port 8091 --dtype bfloat16 --max-model-len 16384 --max-num-seqs 32 \
  --gpu-memory-utilization 0.9 --limit-mm-per-prompt '{"image": 1, "video": 0}' --chat-template-content-format openai \
  --generation-config vllm --enable-prefix-caching --enable-prompt-tokens-details
python benchmark/baselines/run_server.py qwen3.5-9b qwen3.5-9b.jsonl
```

For the 4B, use `Qwen/Qwen3.5-4B`, its revision and `--served-model-name base-4b`. The published runs served the downloaded folder in the same way. The server command was saved for the English runs. The Chinese and Japanese runs were started by the same code, but their command line was not saved.

### nuextract3

A dedicated extraction model, asked in its maker's format.

- Model: `numind/NuExtract3` at `c99dc8f5641b866aa0192b6ea78f84bf9f3535f1`.
- Engines: English on vLLM 0.33.0 (16 in flight); Chinese and Japanese on Transformers (bfloat16, batches of up to 8).
- Input: the page image alone on image rows, the text on text rows.
- Prompt: the document is the only user turn (the text after `neutralize`, or `[image]`). There is no system prompt. Chat-template arguments: `template` = `{"field": "verbatim-string" | "number" | "date" | ["item type"]}` as JSON; `instructions` = one `name: instructions` line per field that has instructions, else null; `enable_thinking` = false.
- Decoding: the maker's temperature 0.2. vLLM: `top_p 1.0, top_k -1, seed 20261108`, at most 1,024 tokens. Transformers: `do_sample=True, temperature 0.2, top_p 1.0, top_k 0`, at most 1,024 tokens, no seed.
- Parsing: remove an empty think block, then one surrounding ``` fence, then `parse_answer`.
- Run: English 2026-11-15, Chinese and Japanese 2026-11-06.
- DRCD asks each question in the field's instructions; NuExtract3 gets 1 of 948 DRCD fields right.

```bash
MODEL=$(hf download numind/NuExtract3 --revision c99dc8f5641b866aa0192b6ea78f84bf9f3535f1)
VLLM_USE_FLASHINFER_SAMPLER=0 vllm serve $MODEL --served-model-name nuextract3 --host 127.0.0.1 --port 8091 --dtype bfloat16 --max-model-len 32768 --max-num-seqs 16 \
  --gpu-memory-utilization 0.9 --limit-mm-per-prompt '{"image": 1, "video": 0}' --chat-template-content-format openai \
  --generation-config vllm
python benchmark/baselines/run_server.py nuextract3 nuextract3.jsonl --parts $EN
# stop the server, then on the same GPU:
python benchmark/baselines/run_transformers.py nuextract3 nuextract3.jsonl --parts drcd,jawildtext
```

This server had no prefix cache, unlike the others.

### gemma-4-e4b

- Model: `google/gemma-4-E4B-it` at `4ecc2ba63bcac23ba4a767fc87025b1450f84c9c`.
- Engines: English on vLLM 0.33.0 (16 in flight); Chinese and Japanese on Transformers (`AutoModelForMultimodalLM`, bfloat16, batches of up to 8).
- Input: the page image alone on image rows, the text on text rows.
- Prompt: `general-v7-en`. Text rows: `build_messages` (the whole user message passes through `neutralize`). Image rows differ from the Qwen layout: the image comes first and the text keeps an empty material line, `[image, text "Material:\n\n\nfields:\n{fields}"]`.
- Decoding: temperature 0, at most 1,024 tokens, `enable_thinking` false.
- Parsing: remove an empty think or thought block, then one ``` fence, then `parse_answer`.
- Run: English 2026-11-15, Chinese and Japanese 2026-11-06.

```bash
MODEL=$(hf download google/gemma-4-E4B-it --revision 4ecc2ba63bcac23ba4a767fc87025b1450f84c9c)
VLLM_USE_FLASHINFER_SAMPLER=0 vllm serve $MODEL --served-model-name gemma-4-e4b --host 127.0.0.1 --port 8091 --dtype bfloat16 --max-model-len 32768 --max-num-seqs 32 \
  --gpu-memory-utilization 0.9 --limit-mm-per-prompt '{"image": 1, "video": 0}' --chat-template-content-format openai \
  --generation-config vllm --enable-prefix-caching --enable-prompt-tokens-details
python benchmark/baselines/run_server.py gemma-4-e4b gemma-4-e4b.jsonl --parts $EN
# stop the server, then:
python benchmark/baselines/run_transformers.py gemma-4-e4b gemma-4-e4b.jsonl --parts drcd,jawildtext
```

### gemma-4-31b

- Model: `google/gemma-4-31B-it-qat-q4_0-gguf` at `59dde24573e7e61570dba08b18a2e1fe246955ed`, file `gemma-4-31B_q4_0-it.gguf` (the maker's quantization-aware Q4_0).
- Engine: llama.cpp `llama-server`, tag `v0.9.0`, `-ngl 999 -c 32768 -np 4 --jinja`, 4 requests in flight.
- Input: text on every row, including image rows (OCR text).
- Prompt: `build_messages` with `general-v7-en`. `neutralize` uses the Gemma 4 E4B tokenizer (same vocabulary), since the GGUF repository has none.
- Request: `{"messages", "temperature": 0, "max_tokens": 1024, "chat_template_kwargs": {"enable_thinking": false}}`. Every other sampler setting is llama-server's default.
- Parsing: as Gemma 4 E4B.
- Run: English 2026-11-16, Chinese and Japanese 2026-11-06.

```bash
hf download google/gemma-4-31B-it-qat-q4_0-gguf gemma-4-31B_q4_0-it.gguf \
  --revision 59dde24573e7e61570dba08b18a2e1fe246955ed --local-dir gguf
llama.cpp/build/bin/llama-server -m gguf/gemma-4-31B_q4_0-it.gguf -ngl 999 -c 32768 -np 4 --jinja --host 127.0.0.1 --port 8089
python benchmark/baselines/run_server.py gemma-4-31b gemma-4-31b.jsonl
```

With `-np 4` each request gets a quarter of the context, 8,192 tokens. In the English run one document of about 8,400 tokens was rejected (HTTP 400) and the run stopped at 314 of 343 documents. The last 29 English documents were then run with `-np 1` and one request in flight. To do the same, rerun with `-np 1` and `--concurrency 1` after the first pass; the runner skips the documents already answered. For a single pass instead, start the server with `-np 1` (or a larger `-c`) from the beginning; answers can then differ slightly from the published file through batching.

### llm-jp-4.1-8b

- Model: `llm-jp/llm-jp-4.1-8b-thinking` at `7c19bc90e49b717381e4f474ee95964c05217a28`. Its tokenizer needs `trust_remote_code=True`.
- Engine: Transformers, bfloat16, batches of up to 8.
- Input: text on every row (OCR text on image rows).
- Prompt: `build_messages` with `general-v7-en`, chat template with `reasoning_effort="low"`. The model has no switch to turn thinking off.
- Decoding: greedy, at most 4,096 new tokens (thinking needs room), decoded with special tokens kept.
- Parsing: the text after the last `<|channel|>final<|message|>` (empty when there is none), then think-block and fence removal, then `parse_answer`.
- Run: English 2026-11-16, Chinese and Japanese 2026-11-06.

```bash
python benchmark/baselines/run_transformers.py llm-jp-4.1-8b llm-jp-4.1-8b.jsonl
```

### granite-4.2-8b

- Model: `ibm-granite/granite-4.2-8b` at `a7042144125ce5ae64f89610e8289647fc000b9a`.
- Engine: Transformers, bfloat16, batches of up to 8.
- Input: text on every row (OCR text on image rows).
- Prompt: `build_messages` with `general-v7-en`, `enable_thinking` false.
- Decoding: greedy, at most 1,024 tokens.
- Parsing: think-block and fence removal, then `parse_answer`. Granite answers `""` for some fields the document does not state; that is written as null.
- Run: English 2026-11-16, Chinese and Japanese 2026-11-06.

```bash
python benchmark/baselines/run_transformers.py granite-4.2-8b granite-4.2-8b.jsonl
```

### lfm2-1.2b-extract

- Model: `LiquidAI/LFM2-1.2B-Extract` at `e68bdd9af162cfca7d806b456a7a56406e6194fa`.
- Engine: Transformers, bfloat16, batches of up to 8.
- Input: text on every row (OCR text on image rows).
- Prompt: the maker's format. System = `"Identify and extract information matching the following schema.\nReturn data as a JSON object. Missing data should be omitted.\n\n"` followed by one `name: instructions` line per field (just `name:` when a field has none). User = the text after `neutralize`.
- Decoding: greedy, at most 1,024 tokens.
- Parsing: think-block and fence removal; then, in number fields (and number lists), a string becomes its first number (`"¥3,890"` → 3890); then `parse_answer`. A field the model leaves out is null.
- Run: English 2026-11-16, Chinese and Japanese 2026-11-06.

```bash
python benchmark/baselines/run_transformers.py lfm2-1.2b-extract lfm2-1.2b-extract.jsonl
```

### gliner2.5-multi

- Model: `fastino/gliner2.5-multi-v1` at `7b005274e82da37dcf1f5fd9d6a2ef413c6a004c`.
- Engine: `gliner2[local]==2.1.0` (the version installed; the run did not record it), `AutoExtractor`, on the GPU.
- Input: text on every row (OCR text on image rows).
- Request: labels `{name: instructions, or the name when there are none}`; `extract_entities_long(text, labels, include_confidence=True, include_spans=True)` at the default threshold.
- Answers from spans: a list field gets every span text in reading order (null when there is none); any other field the highest-confidence span; a number field the first number in that span. The result then goes through `parse_answer` like every other model.
- Run: English 2026-11-16, Chinese and Japanese 2026-11-06.

```bash
PYTHONPATH=. /path/to/gliner-env/bin/python benchmark/baselines/run_gliner.py gliner2.5-multi.jsonl
```

### clairic

Cloudflare's hosted extraction API.

- Model: `@cf/cloudflare/clairic`. `POST https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/ai/run/@cf/cloudflare/clairic`, bearer `$CLOUDFLARE_API_TOKEN`.
- Input: text on every row (OCR text on image rows).
- Request: `{"model": "clairic", "state": text, "fields": {name: schema}}`, all fields in one request. Schema: `{"type"}`, plus `"items"` for a list (default `"text"`), `"instructions"` when the field has them, and for a duration `"unit"` (the gold's smallest unit) with `"decimals": 2`. Field types the API does not take (times, durations and datetimes inside lists, tables) are left out and listed in `skipped_fields`; the held-back half has none.
- Field names the API rejects (it takes `[A-Za-z_][A-Za-z0-9_.-]{0,63}`) are renamed (`"Application date"` → `"Application_date"`) and mapped back. On the held-back half this applies to 330 forms fields and 111 companies-house fields, all in the 2026-11-12 runs.
- Parsing: the API returns `{name: {"value", ...}}`. Each value is rewritten into the benchmark's notation: whole floats become integers, `:00` seconds are dropped from times, durations become ISO 8601. **This rewrite reads the gold answer.** An ISO date whose month and day match a gold written without a year becomes that gold, and an ISO date that is one reading of an ambiguous numeric gold (`5/8/2024`) becomes that gold. A duration equal to the gold's length becomes the gold string. The rewrite only removes notation differences, so it can only raise Clairic's score. On the English held-back documents the gold-reading part changed 3 of 3,175 answers, all dates.
- Retries: up to 4 attempts on HTTP 429, 5xx and network errors, timeout 180 s, 4 requests in flight.
- Run: varex, drcd and jawildtext 2026-11-06; receipts, extractbench, forms and companies-house 2026-11-12.

```bash
export CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=...
python benchmark/baselines/run_hosted.py clairic clairic.jsonl
```

The original runs sent documents in a shuffled page order so that a run stopped by the daily free allowance was a random sample. Order does not change the answers, so the runner keeps file order.

### claude-haiku, claude-sonnet, gpt-6-luna

Hosted general models, asked with fdem-9b's prompt.

- Models and settings:
  - `claude-haiku-5-5`: `POST https://api.anthropic.com/v1/messages`, `anthropic-version: 2026-10-21`, `max_tokens` 8192, `thinking {"type": "disabled"}`.
  - `claude-sonnet-5-5`: the same, but `thinking {"type": "between_tools"}`, since Sonnet does not accept `"disabled"`.
  - `gpt-6-luna`: `POST https://api.openai.com/v1/chat/completions`, `reasoning_effort "none"`, `response_format {"type": "json_object"}`, `max_completion_tokens` 8192.
  - No temperature or other sampling setting is sent: the provider's defaults apply.
- Input: the page image alone on image rows (Claude: a base64 `image` block, at most 5 MB of base64; GPT: an `image_url` data URI with `"detail": "high"`), the text on text rows. No resizing.
- Prompt: the `general-v7-en` system prompt. Text rows: user = `"Material:\n{text}\n\nfields:\n{fields}"` **without** `neutralize` (it needs a tokenizer these APIs do not expose). Image rows: `[text "Material:\n", image, text "\n\nfields:\n{fields}"]`.
- Parsing: remove one ``` fence, then `parse_answer`. For Claude only the text blocks are read.
- Retries: up to 5 attempts on HTTP 429, 5xx and network errors, waiting 10, 20, 40 and 80 s; timeout 300 s; 4 requests in flight.
- Run: drcd and jawildtext 2026-11-06 (Haiku, Luna) and 2026-11-07 (Sonnet). Receipts, extractbench, forms, companies-house and 55 of the varex documents 2026-11-12 (the first 10 extractbench pages came from a trial on 2026-11-11). The other 145 varex documents 2026-11-16.

```bash
export CLAUDE_API_KEY=...          # claude-haiku, claude-sonnet
export OPENAI_API_KEY=...          # gpt-6-luna
python benchmark/baselines/run_hosted.py claude-haiku claude-haiku.jsonl
```

Claude Sonnet was added to the comparison after the first scores on drcd, jawildtext and varex had been seen. It is also one of the reviewers behind `verdicts.jsonl`.

## What reproduces exactly and what does not

The runners were checked against the code and records of the published runs:

- For every held-back document and every model, the request the runner builds (messages, chat-template arguments, request body, or the rendered Transformers prompt) equals the one the original code built.
- Feeding the stored outputs of the original runs through the runners' parsing gives the published answer files exactly: 933 of 933 documents for each of the 13 models.

What a rerun can still change:

| Situation | Effect |
|---|---|
| Greedy local runs (Qwen, Gemma 4, llm-jp, Granite, LFM2) | Same answers up to batching effects: the number of requests in flight, batch composition and padding change floating-point sums, which can flip a token now and then. |
| NuExtract3 English (vLLM) | Sampled, with a fixed seed per request. Should repeat on the same vLLM version and GPU. |
| NuExtract3 Chinese and Japanese (Transformers) | Sampled at temperature 0.2 with no seed. A rerun gives different answers. |
| Transformers batches | The original Chinese and Japanese runs batched over files that also held 30 core documents each, so batch composition differs from a held-back-only rerun. |
| Gemma 4 31B English | The first 314 documents ran with 8,192 tokens per slot and 4 in flight, the last 29 with the full 32,768 and 1 in flight. |
| Hosted APIs (Claude, GPT, Clairic) | Provider-side sampling, and the provider may update the model behind the same name. Expect different answers. |
| Clairic | The notation rewrite reads the gold answers. It can only raise Clairic's score. |

Engine details that were not recorded and are not known:

- The installed Transformers, PyTorch and accelerate versions for the Transformers runs (the versions above come from the lock file, not from the runs).
- The installed gliner2 version (2.1.0 was requested) and the exact llama.cpp build (tag v0.9.0 was checked out).
- The vLLM `--gpu-memory-utilization` and `--max-num-seqs` of the 2026-11-16 Chinese and Japanese runs of the Qwen bases.
- The time zone of the recorded clock times; the dates above are as recorded.

## Using the core half

`--data benchmark/data/core.jsonl` runs the same requests on the core half. Its `types` rows have times, datetimes, durations and tables: NuExtract3's template has no type for times or datetimes, so those rows fail, and Clairic leaves out the field types it does not take (`skipped_fields`).
