# Results

Two benchmark sets, both in [benchmark/](../benchmark/README.md):

- **Held-back half**: 933 documents (343 English, 270 Traditional Chinese DRCD passages, 320 Japanese JaWildText receipts), 15 models.
- **Real-usage set**: 198 business, legal, government and web documents in English and Chinese, 6 models.

Every model answered the same documents. An answer is right when it equals the expected (gold) answer or a listed alternative after Unicode, case and whitespace folding. Every other filled answer was judged by reviewers who did not see which model wrote it. Right, Wrong and Blank count the fields the document states. "Filled / empty fields" counts fields the document leaves empty that the model filled anyway. "Unreviewed" counts filled answers with no verdict; it is 0 everywhere here. The last column, where present, is (Wrong + filled empty fields) per 100 fields and is computed from the other columns. The scoring rules are in [benchmark/README.md](../benchmark/README.md#scoring).

The fdem-4b and fdem-9b answers come from the released merged weights (vLLM 0.33.0, one RTX 5090) and equal the answers of the earlier evaluation run on 99.70% (fdem-4b) and 99.81% (fdem-9b) of the held-back field answers and on 98.53% and 99.50% of the real-usage ones.

## Held-back half

How models were given each row: fdem, the Qwen3.5 base models, NuExtract3, Gemma 4 E4B, Claude Haiku, Claude Sonnet and GPT-6 Luna got the page image alone on the 313 image rows. Gemma 4 31B, LLM-jp-4.1 8B, Granite 4.2 8B, LFM2 1.2B Extract, GLiNER2.5 and Clairic take text only and got the row's OCR text instead, so they are compared on text, not on the page. Every model got the text on text rows. The Qwen3.5 base models were asked with fdem-9b's prompt. Engines, prompts and decoding per model: [benchmark/baselines/README.md](../benchmark/baselines/README.md).

"clairic (preview)" is Cloudflare's hosted extraction API as it was in November 2026, before the current Clairic and Clairic-flash endpoints. Its runner rewrites answer notation and reads the gold for some dates; on the English documents that changed 3 of 3,175 answers, all in Clairic's favour.

### English

343 documents: receipts, business PDFs, UK and US government forms, and UK company filings. 2,957 stated fields, 218 empty.

<!-- from: .venv/bin/python benchmark/score.py (section "English"; rows regrouped; last column derived) -->
| Model | Right | Wrong | Blank | Unreviewed | Filled / empty fields | Documents fully right | Wrong + filled per 100 |
|---|---|---|---|---|---|---|---|
| **fdem-9b** | 2,900 | 19 | 38 | 0 | 8 / 218 | 302 / 343 | 0.85 |
| **fdem-4b** | 2,899 | 30 | 28 | 0 | 7 / 218 | 297 / 343 | 1.17 |
| *Open, 9B or less* | | | | | | | |
| nuextract3 | 2,897 | 30 | 30 | 0 | 19 / 218 | 281 / 343 | 1.54 |
| qwen3.5-9b (base model) | 2,915 | 20 | 22 | 0 | 33 / 218 | 285 / 343 | 1.67 |
| qwen3.5-4b (base model) | 2,892 | 48 | 17 | 0 | 39 / 218 | 269 / 343 | 2.74 |
| llm-jp-4.1-8b | 2,702 | 131 | 124 | 0 | 37 / 218 | 214 / 343 | 5.29 |
| granite-4.2-8b | 2,677 | 150 | 130 | 0 | 48 / 218 | 198 / 343 | 6.24 |
| gemma-4-e4b | 2,434 | 310 | 213 | 0 | 19 / 218 | 138 / 343 | 10.36 |
| lfm2-1.2b-extract | 1,717 | 313 | 927 | 0 | 70 / 218 | 74 / 343 | 12.06 |
| gliner2.5-multi | 1,558 | 970 | 429 | 0 | 119 / 218 | 21 / 343 | 34.30 |
| *Larger or hosted* | | | | | | | |
| claude-sonnet | 2,894 | 10 | 53 | 0 | 0 / 218 | 302 / 343 | 0.31 |
| claude-haiku | 2,891 | 22 | 44 | 0 | 2 / 218 | 295 / 343 | 0.76 |
| gpt-6-luna | 2,876 | 42 | 39 | 0 | 12 / 218 | 275 / 343 | 1.70 |
| gemma-4-31b | 2,825 | 64 | 68 | 0 | 8 / 218 | 266 / 343 | 2.27 |
| clairic (preview) | 2,635 | 271 | 51 | 0 | 73 / 218 | 171 / 343 | 10.83 |

### Chinese (DRCD)

270 Traditional Chinese passages, 948 questions. Every passage states its answers, so there is no empty-field column. Each question is in the field's `instructions`; models that do not read instructions (NuExtract3, GLiNER2.5, LFM2) score near zero.

<!-- from: .venv/bin/python benchmark/score.py (section "Chinese (DRCD)"; rows regrouped) -->
| Model | Right | Wrong | Blank | Unreviewed | Filled / empty fields | Documents fully right |
|---|---|---|---|---|---|---|
| **fdem-9b** | 915 | 23 | 10 | 0 | - | 240 / 270 |
| **fdem-4b** | 890 | 31 | 27 | 0 | - | 221 / 270 |
| *Open, 9B or less* | | | | | | |
| nuextract3 | 1 | 946 | 1 | 0 | - | 0 / 270 |
| qwen3.5-9b (base model) | 645 | 17 | 286 | 0 | - | 164 / 270 |
| qwen3.5-4b (base model) | 875 | 45 | 28 | 0 | - | 210 / 270 |
| llm-jp-4.1-8b | 905 | 35 | 8 | 0 | - | 230 / 270 |
| granite-4.2-8b | 759 | 185 | 4 | 0 | - | 170 / 270 |
| gemma-4-e4b | 914 | 32 | 2 | 0 | - | 238 / 270 |
| lfm2-1.2b-extract | 18 | 790 | 140 | 0 | - | 0 / 270 |
| gliner2.5-multi | 32 | 49 | 867 | 0 | - | 0 / 270 |
| *Larger or hosted* | | | | | | |
| claude-sonnet | 927 | 5 | 16 | 0 | - | 251 / 270 |
| claude-haiku | 871 | 8 | 69 | 0 | - | 215 / 270 |
| gpt-6-luna | 926 | 18 | 4 | 0 | - | 249 / 270 |
| gemma-4-31b | 934 | 7 | 7 | 0 | - | 258 / 270 |
| clairic (preview) | 931 | 17 | 0 | 0 | - | 254 / 270 |

### Japanese (JaWildText receipts)

320 receipts given as text. 1,077 stated fields, 156 empty.

<!-- from: .venv/bin/python benchmark/score.py (section "Japanese (JaWildText)"; rows regrouped; last column derived) -->
| Model | Right | Wrong | Blank | Unreviewed | Filled / empty fields | Documents fully right | Wrong + filled per 100 |
|---|---|---|---|---|---|---|---|
| **fdem-9b** | 1,026 | 49 | 2 | 0 | 6 / 156 | 267 / 320 | 4.46 |
| **fdem-4b** | 1,048 | 23 | 6 | 0 | 8 / 156 | 285 / 320 | 2.51 |
| *Open, 9B or less* | | | | | | | |
| nuextract3 | 1,044 | 32 | 1 | 0 | 107 / 156 | 190 / 320 | 11.27 |
| qwen3.5-9b (base model) | 1,025 | 51 | 1 | 0 | 88 / 156 | 192 / 320 | 11.27 |
| qwen3.5-4b (base model) | 1,001 | 75 | 1 | 0 | 61 / 156 | 207 / 320 | 11.03 |
| llm-jp-4.1-8b | 1,035 | 36 | 6 | 0 | 77 / 156 | 210 / 320 | 9.16 |
| granite-4.2-8b | 1,005 | 66 | 6 | 0 | 56 / 156 | 215 / 320 | 9.89 |
| gemma-4-e4b | 1,044 | 32 | 1 | 0 | 38 / 156 | 255 / 320 | 5.68 |
| lfm2-1.2b-extract | 14 | 2 | 1,061 | 0 | 5 / 156 | 2 / 320 | 0.57 |
| gliner2.5-multi | 705 | 143 | 229 | 0 | 94 / 156 | 47 / 320 | 19.22 |
| *Larger or hosted* | | | | | | | |
| claude-sonnet | 1,065 | 0 | 12 | 0 | 0 / 156 | 311 / 320 | 0.00 |
| claude-haiku | 1,060 | 10 | 7 | 0 | 2 / 156 | 303 / 320 | 0.97 |
| gpt-6-luna | 1,074 | 2 | 1 | 0 | 8 / 156 | 309 / 320 | 0.81 |
| gemma-4-31b | 1,069 | 6 | 2 | 0 | 9 / 156 | 303 / 320 | 1.22 |
| clairic (preview) | 999 | 76 | 2 | 0 | 20 / 156 | 230 / 320 | 7.79 |

## Real-usage set

198 documents: 140 English, 53 Traditional Chinese and 5 Simplified Chinese; 73 business, 68 legal and government, 57 web text (job posts, product pages, emails and the like). 63 are public documents as published, 75 are public templates filled with fictional values, and 60 were written for the benchmark. 25 are given as a page image, the rest as text. 1,765 stated fields, 390 empty. Each document's source and licence: [benchmark/licenses/real-usage.md](../benchmark/licenses/real-usage.md).

How models were run: fdem-4b with its own prompt (`general-v8-en`), fdem-9b and both base models with fdem-9b's prompt (`general-v7-en`), NuExtract3 with its maker's template, all on vLLM 0.33.0 with the page image alone on image rows. clairic-flash is Cloudflare's hosted `@cf/cloudflare/clairic-flash`, given the same input (the page image on image rows).

<!-- from: .venv/bin/python benchmark/score.py --data benchmark/data/real-usage.jsonl (rows regrouped; last column derived) -->
| Model | Right | Wrong | Blank | Unreviewed | Filled / empty fields | Documents fully right | Wrong + filled per 100 |
|---|---|---|---|---|---|---|---|
| **fdem-9b** | 1,607 | 119 | 39 | 0 | 21 / 390 | 100 / 198 | 6.50 |
| **fdem-4b** | 1,573 | 126 | 66 | 0 | 21 / 390 | 84 / 198 | 6.82 |
| qwen3.5-9b (base model) | 1,636 | 105 | 24 | 0 | 67 / 390 | 93 / 198 | 7.98 |
| qwen3.5-4b (base model) | 1,577 | 152 | 36 | 0 | 92 / 390 | 66 / 198 | 11.32 |
| nuextract3 | 1,583 | 160 | 22 | 0 | 77 / 390 | 68 / 198 | 11.00 |
| *Hosted, partial* | | | | | | | |
| clairic-flash | 882 | 79 | 47 | 0 | 25 / 203 | 60 / 142 | 8.59 |

clairic-flash has answered 142 of the 198 documents so far, and its row counts only those. On 133 of them it was not asked one or more fields (318 fields in all: currency, document type, item tables and others) because its field schema cannot express them; those fields are listed in the answer line's `skipped_fields` and left out of its row. Its row is therefore not directly comparable to the others.

32 expected answers were corrected after the set was frozen on 2026-11-27: 8 changed values and 24 fields dropped from scoring because two answers were equally defensible. Answers that differ from a corrected value were judged blind again. Every change, with its reason and the document text behind it: [benchmark/data/real-usage-changes.md](../benchmark/data/real-usage-changes.md).

Both fdem models were fixed before this set was answered, and no checkpoint was picked on it.

## fdem-9b and fdem-4b

| | fdem-9b | fdem-4b |
|---|---|---|
| Base model | Qwen3.5-9B | Qwen3.5-4B |
| Weights (bf16) | 19.3 GB | 9.3 GB |
| Prompt version (`fdem.json`) | `general-v7-en` | `general-v8-en` with the type contract |
| Prompt layout | document, then fields | fields, then document |
| English held-back: right / wrong / blank, filled empty | 2,900 / 19 / 38, 8 of 218 | 2,899 / 30 / 28, 7 of 218 |
| Chinese DRCD: right / wrong / blank | 915 / 23 / 10 | 890 / 31 / 27 |
| Japanese receipts: right / wrong / blank, filled empty | 1,026 / 49 / 2, 6 of 156 | 1,048 / 23 / 6, 8 of 156 |
| Real-usage: right / wrong / blank, filled empty | 1,607 / 119 / 39, 21 of 390 | 1,573 / 126 / 66, 21 of 390 |

The type contract: `general-v8-en` asks the model to write every value in its type's standard form (ISO dates, plain numbers). In the benchmark a fdem-4b value that breaks it, such as a date copied as written, counts as blank. The API converts such values in code instead, as it does for fdem-9b.

The layout decides what the prompt cache can reuse: with fdem-9b, several requests on one document; with fdem-4b, many documents with one field list.

## Compressed variants

Each variant was converted from the bf16 release weights and scored on both sets on its own, with fdem building the prompt (GGUF through llama-server and MLX through mlx-vlm, both with fdem's chat backend). Its answers are in `benchmark/answers/variants/` and `benchmark/answers/real-usage/variants/`. "Same answer as bf16" is the share of fields where the variant's answer equals the bf16 model's answer on the same row. Do not assume the bf16 scores for a variant.

### fdem-9b FP8

[fdem-9b-FP8](https://huggingface.co/davidleitw/fdem-9b-FP8). Runtime: vLLM 0.33.0. llm-compressor FP8_DYNAMIC. Real FP8 math on Ada, Hopper and Blackwell GPUs; on an A100 vLLM computes in 16-bit with FP8 weights.

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-fp8.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-fp8.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | 2,902 | 18 | 37 | 8 / 218 | 99.8% |
| Held-back Chinese (948) | 916 | 22 | 10 | - | 98.3% |
| Held-back Japanese (1,077 / 156) | 1,027 | 48 | 2 | 5 / 156 | 99.3% |
| Real-usage (1,765 / 390) | 1,599 | 117 | 49 | 21 / 390 | 97.6% |

### fdem-4b FP8

[fdem-4b-FP8](https://huggingface.co/davidleitw/fdem-4b-FP8). Runtime: vLLM 0.33.0. As for fdem-9b FP8.

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-fp8.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-fp8.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | 2,896 | 32 | 29 | 7 / 218 | 99.4% |
| Held-back Chinese (948) | 891 | 38 | 19 | - | 97.2% |
| Held-back Japanese (1,077 / 156) | 1,048 | 25 | 4 | 10 / 156 | 98.6% |
| Real-usage (1,765 / 390) | 1,575 | 128 | 62 | 23 / 390 | 96.8% |

### fdem-9b GGUF Q8_0

[fdem-9b-GGUF](https://huggingface.co/davidleitw/fdem-9b-GGUF). Runtime: llama.cpp llama-server with the fdem generic backend. BF16 vision projector.

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-gguf-q8_0.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-gguf-q8_0.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | 2,909 | 17 | 31 | 8 / 218 | 99.3% |
| Held-back Chinese (948) | 917 | 21 | 10 | - | 98.7% |
| Held-back Japanese (1,077 / 156) | 1,027 | 48 | 2 | 6 / 156 | 99.8% |
| Real-usage (1,765 / 390) | 1,604 | 116 | 45 | 20 / 390 | 98.5% |

### fdem-9b GGUF Q4_K_M

[fdem-9b-GGUF](https://huggingface.co/davidleitw/fdem-9b-GGUF). Runtime: llama.cpp llama-server with the fdem generic backend. BF16 vision projector.

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-gguf-q4_k_m.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-gguf-q4_k_m.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | 2,905 | 19 | 33 | 10 / 218 | 98.7% |
| Held-back Chinese (948) | 919 | 20 | 9 | - | 95.5% |
| Held-back Japanese (1,077 / 156) | 1,026 | 49 | 2 | 4 / 156 | 97.6% |
| Real-usage (1,765 / 390) | 1,589 | 128 | 48 | 21 / 390 | 93.9% |

### fdem-4b GGUF Q8_0

[fdem-4b-GGUF](https://huggingface.co/davidleitw/fdem-4b-GGUF). Runtime: llama.cpp llama-server with the fdem generic backend. BF16 vision projector.

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-gguf-q8_0.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-gguf-q8_0.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | 2,886 | 36 | 35 | 7 / 218 | 98.7% |
| Held-back Chinese (948) | 889 | 32 | 27 | - | 99.1% |
| Held-back Japanese (1,077 / 156) | 1,048 | 23 | 6 | 8 / 156 | 99.8% |
| Real-usage (1,765 / 390) | 1,575 | 124 | 66 | 20 / 390 | 98.7% |

### fdem-4b GGUF Q4_K_M

[fdem-4b-GGUF](https://huggingface.co/davidleitw/fdem-4b-GGUF). Runtime: llama.cpp llama-server with the fdem generic backend. BF16 vision projector.

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-gguf-q4_k_m.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-gguf-q4_k_m.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | 2,899 | 33 | 25 | 10 / 218 | 97.9% |
| Held-back Chinese (948) | 888 | 41 | 19 | - | 91.1% |
| Held-back Japanese (1,077 / 156) | 1,039 | 33 | 5 | 16 / 156 | 97.1% |
| Real-usage (1,765 / 390) | 1,558 | 148 | 59 | 23 / 390 | 93.3% |

### Ollama

Ollama runs the Q4_K_M GGUF with the Modelfiles in `examples/ollama/`. It was smoke-tested, not benchmarked: on 50 fixed held-back rows (the first 25 text rows and the first 25 page-image rows), the answers of Ollama 0.40.18 were compared with llama-server's answers from the same GGUF. A row counts as the same when every answer on it is identical.

| Model | Rows | Same answer as llama-server | Page images |
|---|---|---|---|
| fdem-9b Q4_K_M | 50 | 44 rows (88%) | all 25 answered |
| fdem-4b Q4_K_M | 50 | 43 rows (86%) | all 25 answered |

### fdem-9b MLX 4-bit

[fdem-9b-MLX-4bit](https://huggingface.co/davidleitw/fdem-9b-MLX-4bit). Runtime: mlx-vlm 0.7.9 on Apple Silicon, through the fdem generic backend.

<!-- pending: release run -->
<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-mlx-4bit.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-mlx-4bit.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | pending | pending | pending | pending | pending |
| Held-back Chinese (948) | pending | pending | pending | - | pending |
| Held-back Japanese (1,077 / 156) | pending | pending | pending | pending | pending |
| Real-usage (1,765 / 390) | pending | pending | pending | pending | pending |

### fdem-4b MLX 4-bit

[fdem-4b-MLX-4bit](https://huggingface.co/davidleitw/fdem-4b-MLX-4bit). Runtime: mlx-vlm 0.7.9 on Apple Silicon, through the fdem generic backend.

<!-- pending: release run -->
<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-mlx-4bit.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-mlx-4bit.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | pending | pending | pending | pending | pending |
| Held-back Chinese (948) | pending | pending | pending | - | pending |
| Held-back Japanese (1,077 / 156) | pending | pending | pending | pending | pending |
| Real-usage (1,765 / 390) | pending | pending | pending | pending | pending |

### fdem-4b MLX 8-bit

[fdem-4b-MLX-8bit](https://huggingface.co/davidleitw/fdem-4b-MLX-8bit). Runtime: mlx-vlm 0.7.9 on Apple Silicon, through the fdem generic backend.

<!-- pending: release run -->
<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-mlx-8bit.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-mlx-8bit.jsonl -->
| Set | Right | Wrong | Blank | Filled empty fields | Same answer as bf16 |
|---|---|---|---|---|---|
| Held-back English (2,957 stated / 218 empty) | pending | pending | pending | pending | pending |
| Held-back Chinese (948) | pending | pending | pending | - | pending |
| Held-back Japanese (1,077 / 156) | pending | pending | pending | pending | pending |
| Real-usage (1,765 / 390) | pending | pending | pending | pending | pending |

## Speed

Every speed number names its hardware and runtime. The bf16, FP8 and GGUF numbers come from the release run on one RTX 5090 (32 GB). The client sent fdem's prompt straight to the server, so fdem's own checks of the answers are not included.

- **bf16 and FP8**: vLLM 0.33.0 with MTP speculative decoding (3 tokens) and `--enable-prefix-caching` alone, the cache emptied before each level. A fixed sample of 200 rows from the core half, from all eight parts, each with its own field list, at 1, 8, 32 and 64 requests in flight. Every row was sent as text; the 121 rows that are page images in the benchmark were sent as their OCR text.
- **GGUF**: llama-server (llama.cpp b11146, 8 slots of 16,384 tokens, all layers on the GPU) at 1 and 8 requests in flight, on the first 50 rows of that sample: business PDFs, receipts and forms, sent as their OCR text. These rows are not the whole sample, so compare GGUF numbers with each other, not with the vLLM rows.
- **MLX**: an Apple Silicon Mac.

Documents per second is the number of documents divided by the time from the first request to the last answer; the median is the time from sending a request to its answer. Peak memory is the most GPU memory in use that nvidia-smi showed during the run. vLLM takes up to 90% of the card when it starts (`--gpu-memory-utilization 0.90`) and fills it with cache, so its peak shows that setting, not what the model needs. A weights upload ran on the same machine during the bf16 runs and the fdem-9b FP8 run at 1 request in flight.

<!-- pending: release run -->
<!-- from: the release run's speed stages on the RTX 5090, 2026-11-28 (speed summaries and nvidia-smi samples of that run; not in this repository) -->
| Variant | Hardware | Runtime | Requests in flight | Documents per second | Median seconds per document | Peak memory |
|---|---|---|---|---|---|---|
| fdem-9b bf16 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 1.5 / 4.8 / 5.6 / 5.6 | 0.557 / 1.414 / 5.337 / 11.329 | 27.6 GiB (reserved) |
| fdem-4b bf16 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 2.5 / 9.0 / 11.4 / 11.6 | 0.345 / 0.704 / 2.372 / 5.597 | 27.8 GiB (reserved) |
| fdem-9b FP8 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 1.9 / 6.7 / 8.3 / 8.4 | 0.442 / 0.997 / 3.406 / 7.808 | 27.6 GiB (reserved) |
| fdem-4b FP8 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 3.0 / 10.9 / 14.8 / 15.1 | 0.289 / 0.599 / 1.823 / 4.303 | 27.8 GiB (reserved) |
| fdem-9b GGUF Q8_0 | RTX 5090 | llama-server | 1 / 8 | 1.0 / 2.2 | 0.812 / 3.399 | 14.1 GiB |
| fdem-9b GGUF Q4_K_M | RTX 5090 | llama-server | 1 / 8 | 1.2 / 2.2 | 0.827 / 3.377 | 11.0 GiB |
| fdem-4b GGUF Q8_0 | RTX 5090 | llama-server | 1 / 8 | 1.3 / 2.0 | 0.728 / 3.512 | 10.2 GiB |
| fdem-4b GGUF Q4_K_M | RTX 5090 | llama-server | 1 / 8 | 1.4 / 2.0 | 0.655 / 3.744 | 8.5 GiB |
| fdem-9b MLX 4-bit | pending | mlx-vlm 0.7.9 | 1 | pending | pending | pending |
| fdem-4b MLX 4-bit / 8-bit | pending | mlx-vlm 0.7.9 | 1 | pending | pending | pending |

### One field list over many documents

Documents read with the same field list, such as one invoice layout over a folder of invoices, share the start of their prompt: fdem's instructions and, for fdem-4b, the field list. vLLM can skip recomputing that start, but on Qwen3.5-based models it skips all of it only when two server flags are on and the start has been sent once on its own. `examples/serve_vllm.sh` sets the flags, and fdem sends the start on its own (one short request, 1 output token) the first time it sees a field list.

Documents per second at 32 requests in flight, one RTX 5090, vLLM 0.33.0 with MTP. "No cache" is `--no-enable-prefix-caching`; "cache" is `--enable-prefix-caching --prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint` with the shared start sent first. NuExtract3 ran on the same server settings with the same priming, which its own client does not do. The batches come from the held-back half.

<!-- from: benchmark/speed/cache-20261128.json, RTX 5090, 2026-11-28 (cells off/cold-32 and fine/primer-32) -->
| Batch | fdem-9b | fdem-4b | fdem-4b FP8 | NuExtract3 |
|---|---|---|---|---|
| 30 English receipts as text (OCR), 6 fields | 6.7 → 12.3 (1.84x) | 21.7 → 32.3 (1.49x) | 28.0 → 38.6 (1.38x) | 27.2 → 31.5 (1.16x) |
| 121 Japanese receipts as text, 4 fields | 7.7 → 13.0 (1.68x) | 28.2 → 40.1 (1.42x) | 36.7 → 49.6 (1.35x) | 38.5 → 39.6 (1.03x) |
| 30 Companies House filings, 15 fields (prompts of 2,800 to 3,800 tokens) | 2.2 → 2.5 (1.15x) | 4.7 → 5.6 (1.19x) | 5.9 → 7.0 (1.17x) | 5.0 → 5.5 (1.10x) |
| 30 English receipts as page images, 6 fields | 1.7 → 1.9 (1.12x) | 3.4 → 3.4 (1.00x) | 4.0 → 3.9 (0.99x) | 3.5 → 3.4 (0.97x) |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://github.com/davidleitw/fdem/raw/master/docs/images/cache-speed-dark.svg">
  <img alt="Documents per second on 30 receipts as text with one field list, one RTX 5090: fdem-9b 6.7 without the cache and 12.3 with it; fdem-4b 21.7 and 32.3; NuExtract3 27.2 and 31.5" src="https://github.com/davidleitw/fdem/raw/master/docs/images/cache-speed-light.svg" width="720">
</picture>

Why the gains differ:

- **The larger the shared start, the larger the gain.** On the English receipts the shared start is 1,025 of a median 1,515 prompt tokens for fdem-9b (its instructions come before the document), 449 of 749 for fdem-4b (instructions and field list), and 196 of 500 for NuExtract3. Cached tokens: 60%, 58% and 36%.
- **Long documents and page images gain little.** Most of the time goes into the document and the answer. With a page image the prompt grows to a median 4,348 tokens (fdem-4b) and 5,114 (fdem-9b), so the shared start is a tenth to a fifth of it.
- **Without the two extra flags, short starts are not reused.** With `--enable-prefix-caching` alone, vLLM keeps the state of Qwen3.5's recurrent layers only every 576 tokens: fdem-9b still gained 1.40x and 1.55x on the two receipt batches, while fdem-4b and NuExtract3, whose starts are shorter than 576 tokens, reused nothing and ran 3 to 6% slower.
- **Sending the first document alone does not help.** A finished request leaves nothing reusable at the end of the shared start, so running one document first and then the rest was slower than sending all at once in 26 of 28 batch and setting pairs, by up to 15%. fdem sends the shared start alone instead.
- **Answers barely change.** In every cache setting, 0 to 2 documents of a batch had any answer different from the no-cache run (0 to 5 for fdem-4b FP8). Sending the same requests one at a time without a cache already changes 0 to 2, from the order in which the GPU adds numbers.

Through fdem itself, on the same GPU with `examples/serve_vllm.sh`. These numbers include fdem's own work for each document (building the prompt, checking and converting the answers). "Without priming" is the same server with fdem's priming request turned off, not the no-cache server above:

<!-- from: final checks on the release machine, 2026-11-28; data in benchmark/speed/library-cache-20261128.json -->
| Through fdem | fdem-4b without priming | fdem-4b with priming | fdem-9b without priming | fdem-9b with priming |
|---|---|---|---|---|
| `extract_many`, 30 English receipts (documents per second) | 20.4 | 27.5 (1.35x) | 9.3 | 10.9 (1.16x) |
| `extract_many`, 121 Japanese receipts (documents per second) | 26.9 | 40.0 (1.49x) | 11.9 | 12.8 (1.08x) |
| HTTP API, 32 requests at once, the same two batches | not measured | 26.9 and 39.7 | not measured | 11.0 and 11.9 |
| One request at a time, median seconds per receipt (English / Japanese) | 0.237 / 0.159 | 0.272 / 0.186 | 0.413 / 0.268 | 0.415 / 0.264 |

fdem-9b gains less here because it already reuses 576 of its 1,025 shared tokens without priming. The cache helps when requests overlap. One request at a time it does not: fdem-4b took 0.035 s longer per English receipt with the cache in use, and fdem-9b took the same time. The slowdown comes from the reuse, not from the flags (fdem-4b one at a time on the server alone: 0.235 s per English receipt without the cache, 0.236 s with the flags and no priming). If you only ever send one request at a time, start vLLM without `--prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint`.

All 144 measurements (four ways of sending each batch, latency percentiles, cached-token shares, the document ids and field list of each batch) are in [benchmark/speed/cache-20261128.json](../benchmark/speed/cache-20261128.json); the numbers through fdem are in [benchmark/speed/library-cache-20261128.json](../benchmark/speed/library-cache-20261128.json).

## Known limits

- **More blanks than the base model.** The untrained Qwen3.5-9B gets more stated fields right on the English held-back documents (2,915 against 2,900) and on the real-usage set (1,636 against 1,607), and has fewer wrong answers on the real-usage set (105 against 119). fdem fills far fewer empty fields (21 against 67 of 390 on the real-usage set).
- **Japanese with fdem-9b.** 49 of 1,077 receipt fields wrong; the untrained Qwen3.5-9B gets 51 wrong, fdem-4b 23.
- **Page images.** Most wrong answers on page images that we checked were reading slips: one character wrong or missing in a name or code.
- **Long text values** are sometimes cut short, and fields that need counting are often left blank.
- **Coverage of the sets.** The Chinese set is reading questions on passages, with no empty fields. The Japanese set is receipts given as text. Neither has page images; Chinese page images appear only in the real-usage set (11 of its 25), and no set has Japanese page images.

## Reproduce

Score the stored answers (no GPU):

```bash
python benchmark/score.py                                          # held-back half
python benchmark/score.py --data benchmark/data/real-usage.jsonl   # real-usage set
```

Rerun an fdem model (page images: unpack the image zip first, see [benchmark/README.md](../benchmark/README.md#page-images)):

```bash
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh &
until curl -sf localhost:8000/v1/health >/dev/null; do sleep 5; done   # wait until it is ready
python benchmark/run.py fdem-9b fdem-9b.jsonl --vllm-url http://127.0.0.1:8091
python benchmark/run.py fdem-9b fdem-9b-real.jsonl --vllm-url http://127.0.0.1:8091 --data benchmark/data/real-usage.jsonl
python benchmark/score.py fdem-9b.jsonl
python benchmark/score.py --data benchmark/data/real-usage.jsonl fdem-9b-real.jsonl
```

A rerun can differ from the stored answers on a few fields where the model's top two choices are nearly tied, because batching changes the arithmetic slightly. New non-matching answers show up as `unreviewed`; judge them before comparing. The comparison models: [benchmark/baselines/README.md](../benchmark/baselines/README.md).
