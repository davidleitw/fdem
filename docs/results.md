# Results

All scores are on the held-back half of the [benchmark](../benchmark/README.md): 933 documents kept out of training and out of model selection for the released 9B. Every model answered the same documents. Answers that did not match the expected answer were judged by reviewers who did not know which model wrote them. `python benchmark/score.py` prints every table on this page.

## English

343 documents: receipts, business PDFs, UK and US government forms, and UK company filings. They state 2,957 of the fields asked and leave 218 unstated. Right, Wrong and Left blank count the stated fields. "Unstated filled" counts the 218 unstated ones. "Wrong or invented" is wrong answers plus unstated fields filled, per 100 fields.

![Wrong or invented values per 100 fields](images/results.svg)

| Model | Right | Wrong | Left blank | Unstated filled | Documents fully right | Wrong or invented per 100 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 2,878 | 24 | 55 | 5 / 218 | 282 / 343 | **0.91** |
| **fdem-4b** | 2,846 | 32 | 79 | 5 / 218 | 257 / 343 | **1.17** |
| *Open, 9B or less* | | | | | | |
| NuExtract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 | 1.54 |
| Qwen3.5-9B (base model) | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 | 1.67 |
| Qwen3.5-4B (base model) | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 | 2.74 |
| LLM-jp-4.1 8B | 2,702 | 131 | 124 | 37 / 218 | 214 / 343 | 5.29 |
| Granite 4.2 8B | 2,677 | 150 | 130 | 48 / 218 | 198 / 343 | 6.24 |
| Gemma 4 E4B | 2,434 | 310 | 213 | 19 / 218 | 138 / 343 | 10.36 |
| LFM2 1.2B Extract | 1,717 | 313 | 927 | 70 / 218 | 74 / 343 | 12.06 |
| GLiNER2.5 multi | 1,558 | 970 | 429 | 119 / 218 | 21 / 343 | 34.30 |
| *Larger or hosted* | | | | | | |
| Claude Sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 | 0.31 |
| Claude Haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 | 0.76 |
| GPT-6 Luna | 2,876 | 42 | 39 | 12 / 218 | 275 / 343 | 1.70 |
| Gemma 4 31B | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 | 2.27 |
| Clairic (hosted extraction API) | 2,635 | 271 | 51 | 73 / 218 | 171 / 343 | 10.83 |

Gemma 4 31B, LLM-jp, Granite, LFM2, GLiNER and Clairic were given the document text on every row, also where the others got the page image. [benchmark/README.md](../benchmark/README.md) says how each model was run.

## fdem-9b and fdem-4b

| | fdem-9b | fdem-4b |
|---|---|---|
| Base model | Qwen3.5-9B | Qwen3.5-4B |
| Weights (bf16) | 19.3 GB | 9.3 GB |
| English stated fields: right / wrong / blank | 2,878 / 24 / 55 | 2,846 / 32 / 79 |
| English unstated fields filled | 5 / 218 | 5 / 218 |
| Chinese (DRCD): right / wrong / blank | 916 / 19 / 13 | 877 / 37 / 34 |
| Japanese (JaWildText): right / wrong / blank | 1,017 / 55 / 5 | 1,046 / 23 / 8 |
| Japanese unstated fields filled | 5 / 156 | 22 / 156 |
| 933 held-back documents on one RTX 5090 | 4.5 min | 2.5 min |
| Prompt layout | Document, then fields | Fields, then document |

The timing is `benchmark/run.py` with 32 requests in flight against `examples/serve_vllm.sh`.

## Chinese (DRCD)

270 Traditional Chinese passages, 948 questions. Every passage states its answers, so there is no unstated column. Each question is in the field's `instructions`; models that do not read instructions score near zero.

| Model | Right | Wrong | Left blank | Documents fully right |
|---|---|---|---|---|
| **fdem-9b** | 916 | 19 | 13 | 240 / 270 |
| **fdem-4b** | 877 | 37 | 34 | 210 / 270 |
| Gemma 4 31B | 934 | 7 | 7 | 258 / 270 |
| Clairic | 931 | 17 | 0 | 254 / 270 |
| Claude Sonnet | 927 | 5 | 16 | 251 / 270 |
| GPT-6 Luna | 926 | 18 | 4 | 249 / 270 |
| Gemma 4 E4B | 914 | 32 | 2 | 238 / 270 |
| LLM-jp-4.1 8B | 905 | 35 | 8 | 230 / 270 |
| Qwen3.5-4B (base model) | 875 | 45 | 28 | 210 / 270 |
| Claude Haiku | 871 | 8 | 69 | 215 / 270 |
| Granite 4.2 8B | 759 | 185 | 4 | 170 / 270 |
| Qwen3.5-9B (base model) | 645 | 17 | 286 | 164 / 270 |
| GLiNER2.5 multi | 32 | 49 | 867 | 0 / 270 |
| LFM2 1.2B Extract | 18 | 790 | 140 | 0 / 270 |
| NuExtract3 | 1 | 946 | 1 | 0 / 270 |

## Japanese (JaWildText receipts)

320 receipts, 1,077 stated fields and 156 unstated.

| Model | Right | Wrong | Left blank | Unstated filled | Documents fully right |
|---|---|---|---|---|---|
| **fdem-4b** | 1,046 | 23 | 8 | 22 / 156 | 271 / 320 |
| **fdem-9b** | 1,017 | 55 | 5 | 5 / 156 | 265 / 320 |
| GPT-6 Luna | 1,074 | 2 | 1 | 8 / 156 | 309 / 320 |
| Gemma 4 31B | 1,069 | 6 | 2 | 9 / 156 | 303 / 320 |
| Claude Sonnet | 1,065 | 0 | 12 | 0 / 156 | 311 / 320 |
| Claude Haiku | 1,060 | 10 | 7 | 2 / 156 | 303 / 320 |
| NuExtract3 | 1,044 | 32 | 1 | 107 / 156 | 190 / 320 |
| Gemma 4 E4B | 1,044 | 32 | 1 | 38 / 156 | 255 / 320 |
| LLM-jp-4.1 8B | 1,035 | 36 | 6 | 77 / 156 | 210 / 320 |
| Qwen3.5-9B (base model) | 1,025 | 51 | 1 | 88 / 156 | 192 / 320 |
| Granite 4.2 8B | 1,005 | 66 | 6 | 56 / 156 | 215 / 320 |
| Qwen3.5-4B (base model) | 1,001 | 75 | 1 | 61 / 156 | 207 / 320 |
| Clairic | 999 | 76 | 2 | 20 / 156 | 230 / 320 |
| GLiNER2.5 multi | 705 | 143 | 229 | 94 / 156 | 47 / 320 |
| LFM2 1.2B Extract | 14 | 2 | 1,061 | 5 / 156 | 2 / 320 |

## Known limits

- **More blanks than the base model.** When unsure, fdem leaves a field empty. On English stated fields it gets 2,878 right against 2,915 for the base Qwen3.5-9B. Each blank comes with a reason and a confidence score.
- **Photos and scans.** It sometimes misreads characters.
- **US government forms.** It sometimes fills a long free-text field with the form's printed instructions.
- **Japanese.** fdem-9b gets 55 of 1,077 receipt fields wrong, and fdem-4b fills 22 of 156 unstated fields.

## Reruns

A rerun of both models with `benchmark/run.py` on one RTX 5090 gave the published answer on 5,350 (fdem-9b) and 5,346 (fdem-4b) of 5,356 fields, and moved the English table by at most 3 fields per column. The published runs did not use the speculative decoding that `examples/serve_vllm.sh` turns on; differences appear where the model's top two choices are nearly tied.
