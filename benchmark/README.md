# FDEM benchmark

1,422 documents with a field list and gold answers each. The benchmark includes every model's answers on the held-back half and the blind verdicts behind the scores, so each number in the main README can be recomputed.

## Files

| Path | What it holds |
|---|---|
| `data/held-back.jsonl` | 933 documents, the half the published scores are on. No model was trained on it. |
| `data/core.jsonl` | 489 documents used during development to compare training runs. Use it for your own development. |
| `answers/<model>.jsonl` | One line per held-back document: `{"id", "answers"}`. |
| `verdicts.jsonl` | The blind verdict on every filled answer that does not match the gold automatically. |
| `images.sha256` | Checksums of the 597 page images. |
| `score.py` | Prints right / wrong / blank, filled empty fields, and fully right documents per model and language. |
| `run.py` | Answers the exam with an fdem model served by vLLM and writes an answers file. |

Each row has these keys:

- `id`, `part` and `set`.
- `arm`. The input the scores use: `image` (the page image alone) or `text`.
- `tags` (source, capture, language).
- `template` and `family`. The form template and its family, where the source has them.
- `hard_extra`. See below.
- `image`. A path under `benchmark/`, or null.
- `state`. The document text. For image rows this is OCR text, and it is not sent in the image arm.
- `fields` and `gold`. A null gold means the document does not state the field. DRCD rows ask each question in the field's `instructions`, so a model that ignores instructions scores near zero there (NuExtract3 gets 1 of 947 right).
- `alternatives`. Optional. Other answers accepted as right.

In `core.jsonl`, `hard_extra` marks the 63 documents added because the 9B model got something wrong on them. Leave them out for an unbiased estimate. 73 gold fixes from a blind audit are already applied in `core.jsonl`.

## Page images

The images are not in git. Download `fdem-benchmark-images.zip` (235 MB) from the [v0.1.0 release](https://github.com/davidleitw/fdem/releases/tag/v0.1.0), then unpack it in this folder and check it:

```bash
cd benchmark
curl -LO https://github.com/davidleitw/fdem/releases/download/v0.1.0/fdem-benchmark-images.zip
unzip -q fdem-benchmark-images.zip        # creates images/<part>/...
shasum -a 256 -c images.sha256            # on Linux: sha256sum -c images.sha256; every line should end in OK
```

Text-only rows (company filings, DRCD, JaWildText, the type questions) need no images.

## Score

```bash
python benchmark/score.py                          # every model in answers/
python benchmark/score.py my-answers.jsonl         # your own file, same format
python benchmark/score.py --data benchmark/data/core.jsonl my-core-answers.jsonl
```

These are the scoring rules:

- An answer is right when it equals the gold or an alternative. Text is compared after NFKC normalization, case folding and whitespace folding. Numbers must be equal numbers. Lists are compared item by item.
- Any other filled answer is scored by its verdict in `verdicts.jsonl`. Verdicts were given blind, without the model's name, by Codex and Claude Sonnet reviewers. Where two reviewers disagreed, the stricter verdict was kept.
  - `info_wrong` counts as wrong.
  - `form_only` (right value, different form) counts as right.
  - `gold_questionable` (the gold itself is doubtful) counts as right.
- A filled answer with no verdict is reported as `unreviewed`, never guessed. Your own model will produce such answers, and you need to judge them yourself.
- An empty string, an empty list and a `{"conflict": [...]}` answer all count as left empty. An empty list is right where the gold is an empty list.

## Run an fdem model

Start the model with `examples/serve_vllm.sh`. `run.py` talks to vLLM directly, so the fdem API the script also starts is not used. Then:

```bash
python benchmark/run.py /path/to/fdem-9b fdem-9b.jsonl --vllm-url http://127.0.0.1:8091
python benchmark/score.py fdem-9b.jsonl
```

`run.py` sends each row exactly as in the published runs:

- Image rows get the image alone and text rows get the text.
- Decoding is greedy.
- The prompt version comes from the model's `fdem.json`.

Answers are taken before the API's source check and conversions, so the score measures the model itself. For fdem-4b (`general-v8-en`) they are taken after the type check, which leaves a date copied as written blank where the API would convert it.

## Models in the answers

- `fdem-4b`, `fdem-9b`: this project.
- `qwen3.5-4b`, `qwen3.5-9b`: the untrained base models, asked with fdem-9b's prompt (`general-v7-en`).
- `nuextract3`, `gemma-4-e4b`, `gemma-4-31b`, `llm-jp-4.1-8b`, `granite-4.2-8b`, `lfm2-1.2b-extract`, `gliner2.5-multi`: other open models.
- `clairic`: a hosted extraction API, given the document text.
- `claude-haiku`, `claude-sonnet`, `gpt-6-luna`: hosted general models.

Claude Sonnet is also one of the two blind reviewers (the other is Codex). Reviewers never saw which model wrote an answer.

## How the held-back half was used

- No model was trained on these documents.
- The exam was cut from documents that had already been used as test sets during development, so earlier candidates of the 9B were scored on many of them before the split.
- Each English set was split at random into the core and held-back halves before any model answer was read. Forms were split by template.
- The released 9B was fixed before the split. The released 4B was picked on the core half; it and one other 4B candidate were then scored on the held-back half.

## Sources and licences

| Part | Held-back / core documents | Source | Licence |
|---|---|---|---|
| varex | 200 / 136 | [IBM VAREX](https://huggingface.co/datasets/ibm-research/VAREX), US government forms with synthetic values | CDLA-Permissive-2.0 ([text](licenses/CDLA-Permissive-2.0.txt)) |
| extractbench | 35 / 55 | [LlamaIndex ExtractBench](https://huggingface.co/datasets/llamaindex/ExtractBench), business PDFs, page images | Apache-2.0 |
| receipts | 30 / 53 | [ReceiptSense](https://huggingface.co/datasets/abdoelsayed/CORU) (CORU), receipt photos, images unchanged, gold answers written for this benchmark | CC BY 4.0 in its card metadata, MIT in its card text |
| forms | 48 / 61 | UK government forms (GOV.UK) filled with fictional values for this benchmark | Open Government Licence v3.0 |
| companies-house | 30 / 43 | UK Companies House accounts filings, as filed | Open Government Licence v3.0 |
| types | 0 / 81 | Requests written for this benchmark to cover dates, times, durations and lists | Apache-2.0 |
| drcd | 270 / 30 | [DRCD](https://github.com/DRCKnowledgeTeam/DRCD), Delta Research Center (Traditional Chinese passages) | CC BY-SA 3.0. This converted copy is shared under the same licence. |
| jawildtext | 320 / 30 | [JaWildText](https://huggingface.co/datasets/llm-jp/jawildtext), llm-jp (Japanese receipts) | Apache-2.0. Its card rules out identifying people or stores and profiling, and those limits apply here too. |

Each row's licence follows its `part`; the repository's Apache-2.0 covers the code only. Contains public sector information licensed under the Open Government Licence v3.0. Documents are published as their sources released them. To have a document removed, open an issue.
