**English** | [中文](README.zh-TW.md)

# FDEM benchmark

Documents, each with a field list and expected ("gold") answers, plus every model's answers, the reviewers' verdicts and the scorer, so every published score can be recomputed without a GPU. Speed numbers come from timing runs: the prompt-cache measurements are in [speed/](speed/), and [docs/results.md](../docs/results.md#speed) marks the timing data that is not in this repository.

| Set | File | Documents | Page images | Stated / empty fields | Models with answers |
|---|---|---|---|---|---|
| Held-back half | `data/held-back.jsonl` | 933 (343 English, 270 Chinese, 320 Japanese) | 313 rows | English 2,957 / 218; Chinese 948 / 0; Japanese 1,077 / 156 | 15, in `answers/` |
| Core half | `data/core.jsonl` | 489 | 305 rows | | none published |
| Real-usage set | `data/real-usage.jsonl` | 198 (140 English, 58 Chinese) | 25 rows | 1,757 / 389 | 6, in `answers/real-usage/` |

- **Held-back half**: the half the published scores are on. fdem was not trained on it.
- **Core half**: used during development to compare versions. Use it for your own development.
- **Real-usage set**: business, legal, government and web documents of the kinds people send to an extraction model: invoices, receipts, contracts, statements, court filings, notices, job posts, product pages, emails. Built after both fdem models were fixed.

## Score

```bash
python benchmark/score.py                                          # held-back half, every file in answers/
python benchmark/score.py --data benchmark/data/real-usage.jsonl   # real-usage set, every file in answers/real-usage/
python benchmark/score.py my-answers.jsonl                         # your own file, same format
python benchmark/score.py --data benchmark/data/core.jsonl my-core-answers.jsonl
```

It prints one table per language group (English, Chinese, Japanese; the real-usage set is one group): right / wrong / blank on stated fields, unreviewed answers, filled empty fields, and fully right documents per model.

### Scoring

- A field whose gold has a value is right, wrong, blank or unreviewed. A field whose gold is null (the document does not state it) is kept empty or filled.
- An answer is right when it equals the gold or one of the row's `alternatives`. Text is compared after NFKC normalization, case folding and whitespace folding. Numbers must be equal numbers. Lists are compared item by item.
- Any other filled answer takes its verdict from `verdicts.jsonl`:
  - `info_wrong` counts as wrong.
  - `form_only` (right value, different form) counts as right.
  - `gold_questionable` (the gold itself is doubtful) counts as right.
- A filled answer with no verdict is reported as `unreviewed`, never guessed. Your own model will produce such answers, and you need to judge them yourself.
- A fill of an empty field (gold null) counts as filled, unless its verdict is `gold_questionable`: then the reviewers doubt that the document leaves the field out, and it counts as kept empty. Only the real-usage set has verdicts on such fills.
- Alternatives are not read when the gold is null.
- Only fields with a key in `gold` are scored. Held-back row `rs-0a382dda46fe` lists `tax_registration_number` in `fields` but has no gold answer for it, so that field is not scored.
- An empty string or a `{"conflict": [...]}` answer counts as left empty. An empty list is right when the gold is an empty list, and counts as left empty otherwise.
- Fields listed in an answer line's `skipped_fields` were not asked of that model and are left out of its counts.
- A document without an answer line is not counted, so a partial run is scored on the documents it covers.

### Verdicts

`verdicts.jsonl` holds 6,989 verdicts, one per line:

```json
{"set": "companies-house", "doc": "ch-Prod223_4346_01617396_20260331", "field": "cash_and_bank_current", "answer": 48932, "tier": "info_wrong"}
```

`set` is the row's `set`, `doc` its `id`, `answer` the exact answer value (any JSON value), `tier` one of `info_wrong`, `form_only`, `gold_questionable`. A verdict applies only to that exact answer on that field of that document.

Verdicts were given by OpenAI Codex and Claude reviewers who never saw which model wrote an answer. Claude Sonnet is also one of the models scored. Where two reviewers disagreed, the stricter verdict was kept.

## Real-usage set

198 documents: 140 English, 53 Traditional Chinese, 5 Simplified Chinese. By area: 73 business, 68 legal and government, 57 web text. By origin:

- **real** (63): taken from a public document: as published, an excerpt, or with personal details removed.
- **template** (75): a public blank form or template, filled in with fictional values for this benchmark.
- **generated** (60): written for this benchmark, following public material where a source is named.

Each row's `tags` give its language (`lang:`), area (`area:`), scenario (`scenario:`, 31 kinds such as `supplier_invoices` or `court_filings`), origin (`method:`) and source format (`format:` `pdf_text`, `html`, `email`, `image`, `pdf_scan`, `text`).

### Gold fixes

The set was frozen on 2026-11-27. Its expected answers were written, checked and adjudicated by Claude models. Two later checks found 39 to change: 6 gold values corrected and 33 fields dropped from scoring because two answers are equally defensible. A dropped field stays in `fields` but not in `gold` (for example, a receipt that prints both a store name and an address for a "store name or location" field).

The second check came from another model family: OpenAI Codex (gpt-6.2-sol) checked all 513 scored fields of 45 documents, drawn at random within each area and language, against the documents. It flagged 18. On review, 10 golds stand; the other 8 fields were dropped because two answers are equally defensible, and one field of the same kind outside the sample was dropped with them.

The data file already includes all changes. Each change, its reason and the document text behind it are in [data/real-usage-changes.md](data/real-usage-changes.md). Answers that differ from a corrected gold were judged blind again; those verdicts are in `verdicts.jsonl`.

### Licences

Each document keeps its own licence. [licenses/real-usage.md](licenses/real-usage.md) lists every document's source, licence and the changes made to it, with the notices the licences require. In summary:

| Licence | Documents |
|---|---|
| CC0 1.0 (mostly documents written for this benchmark) | 65 |
| US federal works, public domain | 41 |
| Taiwan Open Government Data License 1.0 | 35 |
| CC BY 4.0 | 21 |
| UK Open Government Licence v3.0 | 10 |
| MIT (filled HTML templates) | 8 |
| SEC EDGAR public filings | 8 |
| CC BY-SA 3.0 / 4.0 | 4 |
| Other (one document each: New Zealand Crown copyright, Open Government Licence – Canada, EEAS template, Taichung government site, Taiwan and PRC official documents excluded from copyright) | 6 |

## Page images

The images are not in git. Download `fdem-benchmark-images.zip` from the [v0.1.0 release](https://github.com/davidleitw/fdem/releases/tag/v0.1.0), then unpack it in this folder and check it:

```bash
cd benchmark
curl -LO https://github.com/davidleitw/fdem/releases/download/v0.1.0/fdem-benchmark-images.zip
unzip -q fdem-benchmark-images.zip        # creates images/<part>/...
shasum -a 256 -c images.sha256            # on Linux: sha256sum -c images.sha256; every line should end in OK
```

`images.sha256` lists 622 images: 597 for the held-back and core halves (varex 315, forms 109, extractbench 90, receipts 83) and 25 for the real-usage set (`images/real-usage/`). Some pages are shared by several rows, so the 313 held-back image rows use 301 images. Text-only parts (companies-house, drcd, jawildtext, types) need no images.

## Run an fdem model

Start the model with `examples/serve_vllm.sh`. `run.py` talks to vLLM directly on port 8091; the fdem API on port 8000 is not used. Then:

```bash
python benchmark/run.py fdem-9b fdem-9b.jsonl --vllm-url http://127.0.0.1:8091
python benchmark/run.py fdem-9b fdem-9b-real.jsonl --vllm-url http://127.0.0.1:8091 --data benchmark/data/real-usage.jsonl
python benchmark/score.py fdem-9b.jsonl
```

`run.py` sends each row as in the published runs:

- Image rows get the image alone and text rows get the text.
- Decoding is greedy.
- The prompt version comes from the model's `fdem.json` (`general-v7-en` for fdem-9b, `general-v8-en` for fdem-4b).

To score a GGUF or MLX variant, serve it with llama-server, Ollama or mlx-vlm and run `run.py` through fdem's chat backend:

```bash
llama-server -m fdem-4b-Q4_K_M.gguf --mmproj mmproj-fdem-4b-bf16.gguf -c 16384 --jinja --port 8080 &
python benchmark/run.py fdem-4b fdem-4b-gguf-q4_k_m.jsonl --server-kind chat --chat-server-kind llama-server \
  --server-url http://127.0.0.1:8080/v1
```

The first argument, `model_dir` (here `fdem-4b`), needs only the tokenizer and `fdem.json`. `--chat-server-kind` is `llama-server`, `ollama`, `mlx_vlm`, `lm-studio` or `chat` (any other OpenAI-compatible server); `--server-model` names the served model when the server lists more than one.

Answers are taken before the API's source check and conversions, so the score measures the model itself. For fdem-4b, answers also go through its prompt's type contract: a value not written in its type's standard form, such as a date copied as written, is scored as blank, although the API would have converted it.

## Add your own model

1. Write one line per document: `{"id": "<row id>", "answers": {"<field>": <value>, ...}}`. Use null for a field you leave empty. Add `"skipped_fields": [...]` for fields your model was not asked; they are left out of its counts, and you should say so when you publish.
2. Score it: `python benchmark/score.py my-model.jsonl` (add `--data benchmark/data/real-usage.jsonl` for the real-usage set).
3. Judge every `unreviewed` answer without looking at which model wrote it, and append the verdicts in the format above to a copy of `verdicts.jsonl`. Score again with `--verdicts my-verdicts.jsonl` until `Unreviewed` is 0.

The comparison models' runners in [baselines/](baselines/README.md) show how to call an OpenAI-compatible server, Transformers, GLiNER and hosted APIs, and write this format.

## Files

| Path | What it holds |
|---|---|
| `data/held-back.jsonl` | The 933 held-back documents. |
| `data/core.jsonl` | The 489 core documents. |
| `data/real-usage.jsonl` | The 198 real-usage documents. |
| `data/real-usage-changes.md` | The 39 gold fixes to the real-usage set. |
| `answers/<model>.jsonl` | One line per held-back document: `{"id", "answers"}`. |
| `answers/real-usage/<model>.jsonl` | The same for the real-usage set, with `skipped_fields` where a model was not asked a field. |
| `answers/variants/<model>-<variant>.jsonl`, `answers/real-usage/variants/<model>-<variant>.jsonl` | Answers of the compressed variants, `<variant>` one of `fp8`, `gguf-q8_0`, `gguf-q4_k_m`, `mlx-4bit`, `mlx-8bit`. `score.py` does not read this folder by default; pass the files. |
| `verdicts.jsonl` | Reviewers' verdicts on filled answers that match neither the gold nor a listed alternative, for both sets, and on fills of empty fields in the real-usage set. |
| `images.sha256` | Checksums of the 622 page images. |
| `licenses/` | Licence texts and the per-document sources of the real-usage set. |
| `score.py` | The scorer. |
| `run.py` | Runs an fdem model on a set and writes an answers file. |
| `baselines/` | Runs the comparison models the same way and writes answers files. |

Each row has these keys:

- `id`.
- `part`: the source, as in the tables under Sources and licences (`real-usage` for the real-usage set). `set` holds the same value.
- `arm`: the row's input type, `image` (the page image only) or `text`. On the held-back half, `gemma-4-31b`, `llm-jp-4.1-8b`, `granite-4.2-8b`, `lfm2-1.2b-extract`, `gliner2.5-multi` and `clairic` take text only and were given the OCR text (`state`) on image rows.
- `tags`: labels such as language, source, scenario and capture type.
- `template`, `family`: for the GOV.UK form rows only, the form and its group.
- `hard_extra`: in `core.jsonl`, marks the 63 documents added because an earlier 9B got something wrong on them. Leave them out for an unbiased estimate.
- `image`: a path under `benchmark/`, or null.
- `state`: the document text. For image rows it is OCR text, sent only to text-only models.
- `fields` and `gold`. A null gold means the document does not state the field. DRCD rows ask each question in the field's `instructions`, so a model that ignores instructions scores near zero there (NuExtract3 gets 1 of 948 right).
- `alternatives` (optional): other answers accepted as right.

## Models in the answers

Held-back half (`answers/`):

- `fdem-4b`, `fdem-9b`: this project. The fdem-4b and fdem-9b answers come from the released merged weights (vLLM 0.33.0, one RTX 5090) and agree with an earlier evaluation run of the same models, whose answer files are not in this repository, on 99.70% (fdem-4b) and 99.81% (fdem-9b) of the held-back field answers and on 98.53% and 99.50% of the real-usage ones.
- `qwen3.5-4b`, `qwen3.5-9b`: the base models, asked with fdem-9b's prompt (`general-v7-en`).
- `nuextract3`, `gemma-4-e4b`, `gemma-4-31b` (given the document text), `llm-jp-4.1-8b`, `granite-4.2-8b`, `lfm2-1.2b-extract`, `gliner2.5-multi`: other open models.
- `clairic`: Cloudflare's hosted extraction API in its November 2026 preview, given the document text (OCR text on image rows).
- `claude-haiku`, `claude-sonnet`, `gpt-6-luna`: hosted general models.

Real-usage set (`answers/real-usage/`): `fdem-4b` (`general-v8-en`), `fdem-9b`, `qwen3.5-4b` and `qwen3.5-9b` (`general-v7-en`), `nuextract3` (its maker's template), all on vLLM 0.33.0 with the page image alone on image rows; and `clairic-flash` (Cloudflare's hosted `@cf/cloudflare/clairic-flash`, same inputs), which was not asked 445 fields on 187 of the 198 documents because its field schema cannot express them.

Compressed variants of fdem (`answers/variants/`, `answers/real-usage/variants/`) were run with `run.py`: FP8 on vLLM 0.33.0, GGUF through llama-server and MLX through mlx-vlm 0.7.9, both with `--server-kind chat`. Score one with `python benchmark/score.py benchmark/answers/variants/fdem-9b-fp8.jsonl`.

[baselines/README.md](baselines/README.md) records each held-back model's revision, engine, server command, prompt layout and decoding settings.

## How the held-back half was used

- fdem was not trained on these documents.
- The benchmark was cut from documents that had already been used as test sets during development, so earlier versions of the 9B were scored on many of them before the split.
- Each English set was split at random into the core and held-back halves before any model answer was read. Forms were split by template, so no form appears in both halves.
- The released models are continuations of earlier fdem models. Checkpoints were picked on development sets. The held-back half served as a pass/fail check on the picked candidates, against limits written down before each check, and was read several times this way. fdem's held-back scores may therefore be slightly optimistic; the real-usage set, first answered after both models were fixed and not used to pick checkpoints, has no such effect.

## Sources and licences

### Held-back and core halves

| Part | Held-back / core documents | Source | Licence |
|---|---|---|---|
| varex | 200 / 136 | [IBM VAREX](https://huggingface.co/datasets/ibm-research/VAREX), US government forms with synthetic values | CDLA-Permissive-2.0 ([text](licenses/CDLA-Permissive-2.0.txt)) |
| extractbench | 35 / 55 | [LlamaIndex ExtractBench](https://huggingface.co/datasets/llamaindex/ExtractBench), business PDFs, page images | Apache-2.0 |
| receipts | 30 / 53 | [ReceiptSense](https://huggingface.co/datasets/abdoelsayed/CORU) (CORU), receipt photos published by `abdoelsayed` on Hugging Face (paper: [arXiv:2406.04493](https://arxiv.org/abs/2406.04493)). Changes: images unchanged; field lists and gold answers written for this benchmark | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) in its card metadata. Its card text says MIT, but the LICENSE file it links returned 404 on 2026-11-29. Both licences allow redistribution with credit. Card checked at revision [b032b74](https://huggingface.co/datasets/abdoelsayed/CORU/tree/b032b74f26346da8c4c090d37079b51adbadcb6d). |
| forms | 48 / 61 | UK government forms (GOV.UK) filled with fictional values for this benchmark | Open Government Licence v3.0 |
| companies-house | 30 / 43 | UK company accounts as filed on the Companies House public register. Source: Companies House | Companies House makes public-register filings available for public inspection under section 47 of the Copyright, Designs and Patents Act 1988 and sets no rules on how they are used; copyright stays with whoever created each document, and re-users must check third-party copyright themselves ([Companies House statement](https://www.gov.uk/government/publications/companies-house-accreditation-to-information-fair-traders-scheme/public-task-copyright-and-crown-copyright)). |
| types | 0 / 81 | Requests written for this benchmark to cover dates, times, durations and lists | Apache-2.0 |
| drcd | 270 / 30 | [DRCD](https://github.com/DRCKnowledgeTeam/DRCD), Delta Research Center (Delta Electronics): Traditional Chinese passages compiled and adapted from Chinese Wikipedia ([copyright notice](https://github.com/DRCKnowledgeTeam/DRCD#copyright-notice-版權聲明)). Changes: passages turned into field-extraction rows, with field lists and gold answers written for this benchmark | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). This converted copy is shared under the same licence. |
| jawildtext | 320 / 30 | [JaWildText](https://huggingface.co/datasets/llm-jp/jawildtext), llm-jp (Japanese receipts) | Apache-2.0. Its card rules out identifying people or stores and profiling, and those limits apply here too. |

Documents taken from public datasets are reproduced as their sources publish them, so some carry details printed on them, such as store phone numbers, staff names or IDs, guest Wi-Fi details, e-mail addresses and organisations' tax IDs. To have a document removed, open an [issue](https://github.com/davidleitw/fdem/issues).

### Real-usage set

Per document, in [licenses/real-usage.md](licenses/real-usage.md); summary above.

Each row's licence follows its `part` (held-back and core) or its entry in `licenses/real-usage.md` (real-usage). The repository's Apache-2.0 covers the code only. Contains public sector information licensed under the Open Government Licence v3.0. Documents are published as their sources released them, apart from the changes listed. To have a document removed, open an issue.
