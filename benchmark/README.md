# FDEM benchmark

1,422 documents, each with a field list and expected ("gold") answers. They are split into two halves:

- `held-back` (933 documents): the half the published scores are on. No model was trained on it.
- `core` (489 documents): used during development to compare versions. Use it for your own development.

The folder also holds every model's answers on the held-back half and the reviewers' judgments behind the scores, so each number in the main README can be recomputed.

## Score

```bash
python benchmark/score.py                          # every model in answers/
python benchmark/score.py my-answers.jsonl         # your own file, same format
python benchmark/score.py --data benchmark/data/core.jsonl my-core-answers.jsonl
```

It prints right / wrong / blank, filled empty fields and fully right documents per model and language. These are the scoring rules:

- An answer is right when it equals the gold or an alternative. Text is compared after NFKC normalization, case folding and whitespace folding. Numbers must be equal numbers. Lists are compared item by item.
- Any other filled answer is scored by its verdict in `verdicts.jsonl`. Verdicts were given by OpenAI Codex and Claude Sonnet reviewers, who never saw which model wrote an answer. Claude Sonnet is also one of the models scored. Where two reviewers disagreed, the stricter verdict was kept.
  - `info_wrong` counts as wrong.
  - `form_only` (right value, different form) counts as right.
  - `gold_questionable` (the gold itself is doubtful) counts as right.
- A filled answer with no verdict is reported as `unreviewed`, never guessed. Your own model will produce such answers, and you need to judge them yourself.
- An empty string or a `{"conflict": [...]}` answer counts as left empty. An empty list is right when the gold is an empty list, and counts as left empty otherwise.

## Page images

The images are not in git. Download `fdem-benchmark-images.zip` (235 MB) from the [v0.1.0 release](https://github.com/davidleitw/fdem/releases/tag/v0.1.0), then unpack it in this folder and check it:

```bash
cd benchmark
curl -LO https://github.com/davidleitw/fdem/releases/download/v0.1.0/fdem-benchmark-images.zip
unzip -q fdem-benchmark-images.zip        # creates images/<part>/...
shasum -a 256 -c images.sha256            # on Linux: sha256sum -c images.sha256; every line should end in OK
```

Text-only rows (companies-house, drcd, jawildtext, types) need no images.

## Run an fdem model

Start the model with `examples/serve_vllm.sh`. `run.py` talks to vLLM directly on port 8091; the fdem API on port 8000 is not used. Then:

```bash
python benchmark/run.py fdem-9b fdem-9b.jsonl --vllm-url http://127.0.0.1:8091
python benchmark/score.py fdem-9b.jsonl
```

`run.py` sends each row exactly as in the published runs:

- Image rows get the image alone and text rows get the text.
- Decoding is greedy.
- The prompt version comes from the model's `fdem.json`.

A rerun this way on one RTX 5090 took 4.5 minutes for fdem-9b and 2.5 minutes for fdem-4b. It gave the published answer on 5,350 (fdem-9b) and 5,346 (fdem-4b) of the 5,356 fields, and moved the English table by at most 3 fields per column.

Answers are taken before the API's source check and conversions, so the score measures the model itself. For fdem-4b, answers also go through a type check: a date the model copied as written fails it and is scored as blank, although the API would have converted it.

## Files

| Path | What it holds |
|---|---|
| `data/held-back.jsonl` | The 933 held-back documents. |
| `data/core.jsonl` | The 489 core documents. |
| `answers/<model>.jsonl` | One line per held-back document: `{"id", "answers"}`. |
| `verdicts.jsonl` | A reviewer's verdict (`info_wrong`, `form_only`, `gold_questionable`) on every filled answer that does not match the gold exactly. |
| `images.sha256` | Checksums of the 597 page images. |
| `score.py` | The scorer. |
| `run.py` | Runs an fdem model served by vLLM on the benchmark and writes an answers file. |
| `baselines/` | Runs the comparison models the same way and writes answers files. |

Each row has these keys:

- `id`.
- `part`: the source, as in the table under Sources and licences. `set` holds the same value.
- `arm`: the row's input type, `image` (the page image only) or `text`. Most models were given this input. `gemma-4-31b`, `llm-jp-4.1-8b`, `granite-4.2-8b`, `lfm2-1.2b-extract`, `gliner2.5-multi` and `clairic` take text only and were given the OCR text (`state`) on image rows.
- `tags`: free-form labels such as language, source and capture type.
- `template`, `family`: for the GOV.UK form rows only, the form and its group.
- `hard_extra`: in `core.jsonl`, marks the 63 documents added because the 9B got something wrong on them. Leave them out for an unbiased estimate.
- `image`: a path under `benchmark/`, or null.
- `state`: the document text. For image rows it is OCR text, sent only to the text-only models listed under `arm`.
- `fields` and `gold`. A null gold means the document does not state the field. DRCD rows ask each question in the field's `instructions`, so a model that ignores instructions scores near zero there (NuExtract3 gets 1 of 947 right).
- `alternatives` (optional): other answers accepted as right.

## Models in the answers

- `fdem-4b`, `fdem-9b`: this project.
- `qwen3.5-4b`, `qwen3.5-9b`: the base models, asked with fdem-9b's prompt (`general-v7-en`).
- `nuextract3`, `gemma-4-e4b`, `gemma-4-31b` (given the document text), `llm-jp-4.1-8b`, `granite-4.2-8b`, `lfm2-1.2b-extract`, `gliner2.5-multi`: other open models.
- `clairic`: a hosted extraction API, given the document text.
- `claude-haiku`, `claude-sonnet`, `gpt-6-luna`: hosted general models.

`baselines/` has scripts that rerun each of these models as it was run here, and records each model's revision, engine, server command, prompt layout and decoding settings. See [baselines/README.md](baselines/README.md).

## How the held-back half was used

- No model was trained on these documents.
- The benchmark was cut from documents that had already been used as test sets during development, so earlier versions of the 9B were scored on many of them before the split.
- Each English set was split at random into the core and held-back halves before any model answer was read. Forms were split by template, so no form appears in both halves.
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
