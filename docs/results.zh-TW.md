[English](results.md) | **中文**

# <a id="results"></a>成績

兩份 benchmark 考卷，都在 [benchmark/](../benchmark/README.zh-TW.md)：

- **保留的那一半**：933 份文件（英文 343 份、繁體中文 DRCD 文章 270 篇、日文 JaWildText 收據 320 張），15 個模型。
- **真實使用情境集**：198 份英文和中文的商業、法律、政府和網頁文件，6 個模型。

每個模型答的都是同一批文件。答案經過 Unicode、大小寫和空白的統一處理後，跟標準答案（gold）或列出的其他可接受答案相同，就算答對。文件有寫的欄位上，其他填了值的答案都交給審查者判定，審查者看不到答案是哪個模型寫的；真實使用情境集上，沒寫卻填了的答案也審過。「答對、答錯、留空」算的是文件有寫的欄位；「沒寫卻填了 / 沒寫的欄位」算的是文件沒寫、模型卻填了值的欄位。「未審」是沒有判定的已填答案數，這裡全部是 0。有最後一欄的表，最後一欄是（答錯＋沒寫卻填了）每 100 個欄位的數量，由其他欄算出來。計分規則在 [benchmark/README.zh-TW.md](../benchmark/README.zh-TW.md#scoring)。

fdem-4b 和 fdem-9b 的答案來自發布的合併後 weights（vLLM 0.33.0、一張 RTX 5090），跟先前一次評測同樣模型的答案（那次的答案檔不在這個 repo 裡）相比，保留的那一半有 99.70%（fdem-4b）和 99.81%（fdem-9b）的欄位答案相同，真實使用情境集是 98.53% 和 99.50%。

## <a id="held-back-half"></a>保留的那一半

每份文件怎麼給模型：fdem、Qwen3.5 base model、NuExtract3、Gemma 4 E4B、Claude Haiku、Claude Sonnet 和 GPT-6 Luna 在 313 份圖片文件上只拿到頁面圖片。Gemma 4 31B、LLM-jp-4.1 8B、Granite 4.2 8B、LFM2 1.2B Extract、GLiNER2.5 和 Clairic 只收文字，所以拿到的是那份文件的 OCR 文字，比的是讀文字、不是讀頁面。文字文件每個模型都拿到文字。Qwen3.5 base model 用的是 fdem-9b 的 prompt。各模型的推論引擎、prompt 和解碼設定：[benchmark/baselines/README.zh-TW.md](../benchmark/baselines/README.zh-TW.md)。

「clairic（預覽版）」是 Cloudflare 的線上擷取 API 在 2026 年 11 月的版本，早於現在的 Clairic 和 Clairic-flash endpoint。它的執行程式會改寫答案的寫法，某些日期還會參考標準答案；在英文文件上，這改了 3,175 個答案中的 3 個，全都對 Clairic 有利。

### <a id="english"></a>英文

343 份文件：收據、商業 PDF、英國和美國的政府表單，以及英國公司的申報文件。有寫的欄位 2,957 個，沒寫的 218 個。

<!-- from: .venv/bin/python benchmark/score.py (section "English"; rows regrouped; last column derived) -->
| 模型 | 答對 | 答錯 | 留空 | 未審 | 沒寫卻填了 / 沒寫的欄位 | 全對的文件 | 每 100 欄的答錯＋亂填 |
|---|---|---|---|---|---|---|---|
| **fdem-9b** | 2,900 | 19 | 38 | 0 | 8 / 218 | 302 / 343 | 0.85 |
| **fdem-4b** | 2,899 | 30 | 28 | 0 | 7 / 218 | 297 / 343 | 1.17 |
| *開源、9B 級或更小* | | | | | | | |
| nuextract3 | 2,897 | 30 | 30 | 0 | 19 / 218 | 281 / 343 | 1.54 |
| qwen3.5-9b（base model） | 2,915 | 20 | 22 | 0 | 33 / 218 | 285 / 343 | 1.67 |
| qwen3.5-4b（base model） | 2,892 | 48 | 17 | 0 | 39 / 218 | 269 / 343 | 2.74 |
| llm-jp-4.1-8b | 2,702 | 131 | 124 | 0 | 37 / 218 | 214 / 343 | 5.29 |
| granite-4.2-8b | 2,677 | 150 | 130 | 0 | 48 / 218 | 198 / 343 | 6.24 |
| gemma-4-e4b | 2,434 | 310 | 213 | 0 | 19 / 218 | 138 / 343 | 10.36 |
| lfm2-1.2b-extract | 1,717 | 313 | 927 | 0 | 70 / 218 | 74 / 343 | 12.06 |
| gliner2.5-multi | 1,558 | 970 | 429 | 0 | 119 / 218 | 21 / 343 | 34.30 |
| *較大或線上的模型* | | | | | | | |
| claude-sonnet | 2,894 | 10 | 53 | 0 | 0 / 218 | 302 / 343 | 0.31 |
| claude-haiku | 2,891 | 22 | 44 | 0 | 2 / 218 | 295 / 343 | 0.76 |
| gpt-6-luna | 2,876 | 42 | 39 | 0 | 12 / 218 | 275 / 343 | 1.70 |
| gemma-4-31b | 2,825 | 64 | 68 | 0 | 8 / 218 | 266 / 343 | 2.27 |
| clairic（預覽版） | 2,635 | 271 | 51 | 0 | 73 / 218 | 171 / 343 | 10.83 |

### <a id="chinese-drcd"></a>中文（DRCD）

270 篇繁體中文文章，948 個問題。每篇文章都寫了答案，所以沒有沒寫的欄位可算。每個問題放在欄位的 `instructions` 裡；不讀 instructions 的模型（NuExtract3、GLiNER2.5、LFM2）分數接近零。

<!-- from: .venv/bin/python benchmark/score.py (section "Chinese (DRCD)"; rows regrouped) -->
| 模型 | 答對 | 答錯 | 留空 | 未審 | 沒寫卻填了 / 沒寫的欄位 | 全對的文件 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 915 | 23 | 10 | 0 | - | 240 / 270 |
| **fdem-4b** | 890 | 31 | 27 | 0 | - | 221 / 270 |
| *開源、9B 級或更小* | | | | | | |
| nuextract3 | 1 | 946 | 1 | 0 | - | 0 / 270 |
| qwen3.5-9b（base model） | 645 | 17 | 286 | 0 | - | 164 / 270 |
| qwen3.5-4b（base model） | 875 | 45 | 28 | 0 | - | 210 / 270 |
| llm-jp-4.1-8b | 905 | 35 | 8 | 0 | - | 230 / 270 |
| granite-4.2-8b | 759 | 185 | 4 | 0 | - | 170 / 270 |
| gemma-4-e4b | 914 | 32 | 2 | 0 | - | 238 / 270 |
| lfm2-1.2b-extract | 18 | 790 | 140 | 0 | - | 0 / 270 |
| gliner2.5-multi | 32 | 49 | 867 | 0 | - | 0 / 270 |
| *較大或線上的模型* | | | | | | |
| claude-sonnet | 927 | 5 | 16 | 0 | - | 251 / 270 |
| claude-haiku | 871 | 8 | 69 | 0 | - | 215 / 270 |
| gpt-6-luna | 926 | 18 | 4 | 0 | - | 249 / 270 |
| gemma-4-31b | 934 | 7 | 7 | 0 | - | 258 / 270 |
| clairic（預覽版） | 931 | 17 | 0 | 0 | - | 254 / 270 |

### <a id="japanese-jawildtext-receipts"></a>日文（JaWildText 收據）

320 張收據，以文字給模型。有寫的欄位 1,077 個，沒寫的 156 個。

<!-- from: .venv/bin/python benchmark/score.py (section "Japanese (JaWildText)"; rows regrouped; last column derived) -->
| 模型 | 答對 | 答錯 | 留空 | 未審 | 沒寫卻填了 / 沒寫的欄位 | 全對的文件 | 每 100 欄的答錯＋亂填 |
|---|---|---|---|---|---|---|---|
| **fdem-9b** | 1,026 | 49 | 2 | 0 | 6 / 156 | 267 / 320 | 4.46 |
| **fdem-4b** | 1,048 | 23 | 6 | 0 | 8 / 156 | 285 / 320 | 2.51 |
| *開源、9B 級或更小* | | | | | | | |
| nuextract3 | 1,044 | 32 | 1 | 0 | 107 / 156 | 190 / 320 | 11.27 |
| qwen3.5-9b（base model） | 1,025 | 51 | 1 | 0 | 88 / 156 | 192 / 320 | 11.27 |
| qwen3.5-4b（base model） | 1,001 | 75 | 1 | 0 | 61 / 156 | 207 / 320 | 11.03 |
| llm-jp-4.1-8b | 1,035 | 36 | 6 | 0 | 77 / 156 | 210 / 320 | 9.16 |
| granite-4.2-8b | 1,005 | 66 | 6 | 0 | 56 / 156 | 215 / 320 | 9.89 |
| gemma-4-e4b | 1,044 | 32 | 1 | 0 | 38 / 156 | 255 / 320 | 5.68 |
| lfm2-1.2b-extract | 14 | 2 | 1,061 | 0 | 5 / 156 | 2 / 320 | 0.57 |
| gliner2.5-multi | 705 | 143 | 229 | 0 | 94 / 156 | 47 / 320 | 19.22 |
| *較大或線上的模型* | | | | | | | |
| claude-sonnet | 1,065 | 0 | 12 | 0 | 0 / 156 | 311 / 320 | 0.00 |
| claude-haiku | 1,060 | 10 | 7 | 0 | 2 / 156 | 303 / 320 | 0.97 |
| gpt-6-luna | 1,074 | 2 | 1 | 0 | 8 / 156 | 309 / 320 | 0.81 |
| gemma-4-31b | 1,069 | 6 | 2 | 0 | 9 / 156 | 303 / 320 | 1.22 |
| clairic（預覽版） | 999 | 76 | 2 | 0 | 20 / 156 | 230 / 320 | 7.79 |

## <a id="real-usage-set"></a>真實使用情境集

198 份文件：英文 140 份、繁體中文 53 份、簡體中文 5 份；商業 73 份、法律和政府 68 份、網頁文字 57 份（徵才、商品頁、電子郵件之類）。其中 63 份取自公開文件（照原樣、節錄，或拿掉了個人資料），75 份是填入虛構值的公開範本，60 份是為這份 benchmark 寫的。25 份以頁面圖片給模型，其餘是文字。有寫的欄位 1,757 個，沒寫的 389 個。每份文件的來源和授權：[benchmark/licenses/real-usage.zh-TW.md](../benchmark/licenses/real-usage.zh-TW.md)。

模型怎麼跑：fdem-4b 用自己的 prompt（`general-v8-en`），fdem-9b 和兩個 base model 用 fdem-9b 的 prompt（`general-v7-en`），NuExtract3 用它開發者的模板，全部在 vLLM 0.33.0 上跑，圖片文件只給頁面圖片。clairic-flash 是 Cloudflare 的線上服務 `@cf/cloudflare/clairic-flash`，給的輸入相同（圖片文件給頁面圖片）。

<!-- from: .venv/bin/python benchmark/score.py --data benchmark/data/real-usage.jsonl (rows regrouped; last column derived) -->
| 模型 | 答對 | 答錯 | 留空 | 未審 | 沒寫卻填了 / 沒寫的欄位 | 全對的文件 | 每 100 欄的答錯＋亂填 |
|---|---|---|---|---|---|---|---|
| **fdem-9b** | 1,604 | 114 | 39 | 0 | 21 / 389 | 102 / 198 | 6.29 |
| **fdem-4b** | 1,570 | 121 | 66 | 0 | 21 / 389 | 87 / 198 | 6.62 |
| qwen3.5-9b（base model） | 1,633 | 100 | 24 | 0 | 67 / 389 | 96 / 198 | 7.78 |
| qwen3.5-4b（base model） | 1,576 | 147 | 34 | 0 | 92 / 389 | 68 / 198 | 11.14 |
| nuextract3 | 1,580 | 155 | 22 | 0 | 77 / 389 | 70 / 198 | 10.81 |
| *線上服務* | | | | | | | |
| clairic-flash（只算有問的欄位） | 1,198 | 134 | 76 | 0 | 49 / 309 | 72 / 198 | 10.66 |

198 份文件中有 187 份，有一個以上的欄位沒問 clairic-flash（一共 445 個欄位：幣別、文件類型、品項表格等，其中 429 個在其他列有計分），因為它的欄位格式表達不了這些欄位；這些欄位列在答案那一行的 `skipped_fields` 裡，不計入它那一列。所以它那一列不能直接跟其他列比。

考卷在 2026-11-27 定稿後，修正了 39 個標準答案：6 個改了值，33 個欄位因為兩種答案一樣說得通而不再計分。跟修正後的值不同的答案都重新盲審過。每一筆修改、原因和背後的文件文字：[benchmark/data/real-usage-changes.zh-TW.md](../benchmark/data/real-usage-changes.zh-TW.md)。

兩個 fdem 模型都在這份考卷作答前就定案了，也沒有用它挑選訓練存檔。

## <a id="fdem-9b-and-fdem-4b"></a>fdem-9b 和 fdem-4b

| | fdem-9b | fdem-4b |
|---|---|---|
| Base model | Qwen3.5-9B | Qwen3.5-4B |
| Weights（bf16） | 19.3 GB | 9.3 GB |
| Prompt 版本（`fdem.json`） | `general-v7-en` | `general-v8-en`，加上型別約定 |
| Prompt 的排列 | 先文件、後欄位 | 先欄位、後文件 |
| 英文保留文件：答對 / 答錯 / 留空，沒寫卻填了 / 沒寫的欄位 | 2,900 / 19 / 38，8 / 218 | 2,899 / 30 / 28，7 / 218 |
| 中文 DRCD：答對 / 答錯 / 留空 | 915 / 23 / 10 | 890 / 31 / 27 |
| 日文收據：答對 / 答錯 / 留空，沒寫卻填了 / 沒寫的欄位 | 1,026 / 49 / 2，6 / 156 | 1,048 / 23 / 6，8 / 156 |
| 真實使用情境集：答對 / 答錯 / 留空，沒寫卻填了 / 沒寫的欄位 | 1,604 / 114 / 39，21 / 389 | 1,570 / 121 / 66，21 / 389 |

型別約定：`general-v8-en` 要求模型把每個值寫成它型別的標準格式（ISO 日期、純數字）。在 benchmark 裡，fdem-4b 不照這個約定寫的值，例如照抄原文寫法的日期，算成留空。API 則會用程式轉換這種值，跟處理 fdem-9b 的答案一樣。

Prompt 的排列決定了 prompt cache 能重用什麼：fdem-9b 是同一份文件的多個請求，fdem-4b 是同一份欄位清單的很多份文件。

## <a id="compressed-variants"></a>壓縮版本

每個版本都從發布的 bf16 weights 轉換而來，由 fdem 組 prompt，在兩份考卷上各自計分（GGUF 透過 llama-server、MLX 透過 mlx-vlm，兩者都用 fdem 的 chat backend）。答案在 `benchmark/answers/variants/` 和 `benchmark/answers/real-usage/variants/`。「跟 bf16 答案相同」是同一份文件上，這個版本的答案跟 bf16 模型答案相同的欄位比例；真實使用情境集算的是全部 2,179 個有問的欄位，包括不再計分的 33 個。不要直接套用 bf16 的成績。

### fdem-9b FP8

[fdem-9b-FP8](https://huggingface.co/davidleitw/fdem-9b-FP8)。執行環境：vLLM 0.33.0。llm-compressor FP8_DYNAMIC。在 Ada、Hopper、Blackwell 顯示卡上用真正的 FP8 運算；在 A100 上，vLLM 把 weights 存成 FP8，運算用 16-bit。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-fp8.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-fp8.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,902 | 18 | 37 | 8 / 218 | 99.8% |
| 保留的中文（948） | 916 | 22 | 10 | - | 98.3% |
| 保留的日文（1,077 / 156） | 1,027 | 48 | 2 | 5 / 156 | 99.3% |
| 真實使用情境集（1,757 / 389） | 1,596 | 112 | 49 | 21 / 389 | 97.6% |

### fdem-4b FP8

[fdem-4b-FP8](https://huggingface.co/davidleitw/fdem-4b-FP8)。執行環境：vLLM 0.33.0。其他同 fdem-9b FP8。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-fp8.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-fp8.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,896 | 32 | 29 | 7 / 218 | 99.4% |
| 保留的中文（948） | 891 | 38 | 19 | - | 97.2% |
| 保留的日文（1,077 / 156） | 1,048 | 25 | 4 | 10 / 156 | 98.6% |
| 真實使用情境集（1,757 / 389） | 1,572 | 123 | 62 | 23 / 389 | 96.8% |

### fdem-9b GGUF Q8_0

[fdem-9b-GGUF](https://huggingface.co/davidleitw/fdem-9b-GGUF)。執行環境：llama.cpp 的 llama-server，搭配 fdem 的通用 backend。視覺部分是 BF16。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-gguf-q8_0.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-gguf-q8_0.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,909 | 17 | 31 | 8 / 218 | 99.3% |
| 保留的中文（948） | 917 | 21 | 10 | - | 98.7% |
| 保留的日文（1,077 / 156） | 1,027 | 48 | 2 | 6 / 156 | 99.8% |
| 真實使用情境集（1,757 / 389） | 1,601 | 111 | 45 | 20 / 389 | 98.5% |

### fdem-9b GGUF Q4_K_M

[fdem-9b-GGUF](https://huggingface.co/davidleitw/fdem-9b-GGUF)。執行環境：llama.cpp 的 llama-server，搭配 fdem 的通用 backend。視覺部分是 BF16。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-gguf-q4_k_m.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-gguf-q4_k_m.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,905 | 19 | 33 | 10 / 218 | 98.7% |
| 保留的中文（948） | 919 | 20 | 9 | - | 95.5% |
| 保留的日文（1,077 / 156） | 1,026 | 49 | 2 | 4 / 156 | 97.6% |
| 真實使用情境集（1,757 / 389） | 1,586 | 125 | 46 | 21 / 389 | 93.9% |

### fdem-4b GGUF Q8_0

[fdem-4b-GGUF](https://huggingface.co/davidleitw/fdem-4b-GGUF)。執行環境：llama.cpp 的 llama-server，搭配 fdem 的通用 backend。視覺部分是 BF16。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-gguf-q8_0.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-gguf-q8_0.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,886 | 36 | 35 | 7 / 218 | 98.7% |
| 保留的中文（948） | 889 | 32 | 27 | - | 99.1% |
| 保留的日文（1,077 / 156） | 1,048 | 23 | 6 | 8 / 156 | 99.8% |
| 真實使用情境集（1,757 / 389） | 1,572 | 119 | 66 | 20 / 389 | 98.7% |

### fdem-4b GGUF Q4_K_M

[fdem-4b-GGUF](https://huggingface.co/davidleitw/fdem-4b-GGUF)。執行環境：llama.cpp 的 llama-server，搭配 fdem 的通用 backend。視覺部分是 BF16。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-gguf-q4_k_m.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-gguf-q4_k_m.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,899 | 33 | 25 | 10 / 218 | 97.9% |
| 保留的中文（948） | 888 | 41 | 19 | - | 91.1% |
| 保留的日文（1,077 / 156） | 1,039 | 33 | 5 | 16 / 156 | 97.1% |
| 真實使用情境集（1,757 / 389） | 1,555 | 143 | 59 | 23 / 389 | 93.3% |

### Ollama

Ollama 用 `examples/ollama/` 裡的 Modelfile 跑 Q4_K_M 的 GGUF。它在保留的那一半裡固定的 50 列上做了快速測試（前 25 列文字和前 25 列頁面圖片）：拿 Ollama 0.40.18 的答案，跟 llama-server 用同一個 GGUF 的答案比。一列上的每個答案都相同，才算相同。

| 模型 | 列數 | 跟 llama-server 答案相同 | 頁面圖片 |
|---|---|---|---|
| fdem-9b Q4_K_M | 50 | 44 列（88%） | 25 列都有回答 |
| fdem-4b Q4_K_M | 50 | 43 列（86%） | 25 列都有回答 |

### fdem-9b MLX 4-bit

[fdem-9b-MLX-4bit](https://huggingface.co/davidleitw/fdem-9b-MLX-4bit)。執行環境：Apple Silicon 上的 mlx-vlm 0.7.9，透過 fdem 的通用 backend。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-9b-mlx-4bit.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-9b-mlx-4bit.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,903 | 22 | 32 | 13 / 218 | 98.4% |
| 保留的中文（948） | 910 | 31 | 7 | - | 92.4% |
| 保留的日文（1,077 / 156） | 1,023 | 51 | 3 | 7 / 156 | 97.1% |
| 真實使用情境集（1,757 / 389） | 1,591 | 130 | 36 | 28 / 389 | 92.1% |

### fdem-4b MLX 4-bit

[fdem-4b-MLX-4bit](https://huggingface.co/davidleitw/fdem-4b-MLX-4bit)。執行環境：Apple Silicon 上的 mlx-vlm 0.7.9，透過 fdem 的通用 backend。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-mlx-4bit.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-mlx-4bit.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,889 | 31 | 37 | 8 / 218 | 98.3% |
| 保留的中文（948） | 885 | 43 | 20 | - | 90.2% |
| 保留的日文（1,077 / 156） | 1,043 | 31 | 3 | 2 / 156 | 96.0% |
| 真實使用情境集（1,757 / 389） | 1,556 | 139 | 62 | 23 / 389 | 89.6% |

### fdem-4b MLX 8-bit

[fdem-4b-MLX-8bit](https://huggingface.co/davidleitw/fdem-4b-MLX-8bit)。執行環境：Apple Silicon 上的 mlx-vlm 0.7.9，透過 fdem 的通用 backend。

<!-- from: python benchmark/score.py benchmark/answers/variants/fdem-4b-mlx-8bit.jsonl and python benchmark/score.py --data benchmark/data/real-usage.jsonl benchmark/answers/real-usage/variants/fdem-4b-mlx-8bit.jsonl -->
| 考卷 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 跟 bf16 答案相同 |
|---|---|---|---|---|---|
| 保留的英文（有寫 2,957 / 沒寫 218） | 2,895 | 33 | 29 | 9 / 218 | 99.6% |
| 保留的中文（948） | 889 | 32 | 27 | - | 99.4% |
| 保留的日文（1,077 / 156） | 1,048 | 24 | 5 | 8 / 156 | 99.8% |
| 真實使用情境集（1,757 / 389） | 1,574 | 119 | 64 | 21 / 389 | 98.6% |

## <a id="speed"></a>速度

每個速度數字都寫明硬體和執行環境。bf16、FP8 和 GGUF 的數字來自發布時在一張 RTX 5090（32 GB）上的量測。client 直接把 fdem 的 prompt 送到伺服器，所以不包括 fdem 自己檢查答案的部分。

- **bf16 和 FP8**：vLLM 0.33.0，開 MTP 推測解碼（一次多猜 3 個 token），只開 `--enable-prefix-caching`，每換一種同時請求數之前都清空 cache。從開發用的那一半（`core.jsonl`）固定抽 200 列，涵蓋全部八個部分，每列用自己的欄位清單，同時請求數 1、8、32、64。每一列都以文字送出；在 benchmark 裡是頁面圖片的 121 列，送的是它們的 OCR 文字。
- **GGUF**：llama-server（llama.cpp b11146、8 個 slot、每個 16,384 個 token、所有層都放在 GPU 上），同時請求數 1 和 8，用的是上面抽樣的前 50 列：商業 PDF、收據和表單，以 OCR 文字送出。這些列不是整個樣本，所以 GGUF 的數字只能互相比，不要跟 vLLM 的列比。
- **MLX**：一台 Mac mini（Apple M4、16 GB、macOS 15.6），mlx-vlm 0.7.9，一次送一個請求，跑完整個保留的那一半（933 份文件，照 benchmark 給的方式以文字或頁面圖片送出）。mlx-vlm 不記錄每個請求的時間，所以秒數是平均值（總時間除以文件數），不是中位數。這些文件跟 vLLM 的抽樣不同，含頁面圖片，而且一次只送一個請求，所以 MLX 的數字只能互相比，不要跟 vLLM 的列比。

每秒文件數是文件數除以從第一個請求到最後一個答案的時間；中位數是從送出請求到拿到答案的時間。最高記憶體用量是量測期間 nvidia-smi 顯示的最大顯示卡記憶體用量；MLX 則是 mlx-vlm 伺服器加上 fdem client 的最高記憶體占用（Mac 的統一記憶體），不是 nvidia-smi 的讀數。vLLM 啟動時會占用最多 90% 的顯示卡（`--gpu-memory-utilization 0.90`），並用 cache 填滿，所以它的最高用量反映的是這個設定，不是模型需要多少。bf16 的量測，以及 fdem-9b FP8 同時 1 個請求的那次量測進行時，同一台機器也在上傳 weights。

<!-- from: the release run's speed stages on the RTX 5090, 2026-11-28 (speed summaries and nvidia-smi samples of that run; not in this repository); MLX rows: the MLX benchmark runs on the Mac mini, 2026-11-28 to 2026-11-29 (timings.json of each run; not in this repository) -->
| 版本 | 硬體 | 執行環境 | 同時請求數 | 每秒文件數 | 每份文件秒數中位數 | 最高記憶體用量 |
|---|---|---|---|---|---|---|
| fdem-9b bf16 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 1.5 / 4.8 / 5.6 / 5.6 | 0.557 / 1.414 / 5.337 / 11.329 | 27.6 GiB（預留） |
| fdem-4b bf16 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 2.5 / 9.0 / 11.4 / 11.6 | 0.345 / 0.704 / 2.372 / 5.597 | 27.8 GiB（預留） |
| fdem-9b FP8 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 1.9 / 6.7 / 8.3 / 8.4 | 0.442 / 0.997 / 3.406 / 7.808 | 27.6 GiB（預留） |
| fdem-4b FP8 | RTX 5090 | vLLM 0.33.0 | 1 / 8 / 32 / 64 | 3.0 / 10.9 / 14.8 / 15.1 | 0.289 / 0.599 / 1.823 / 4.303 | 27.8 GiB（預留） |
| fdem-9b GGUF Q8_0 | RTX 5090 | llama-server | 1 / 8 | 1.0 / 2.2 | 0.812 / 3.399 | 14.1 GiB |
| fdem-9b GGUF Q4_K_M | RTX 5090 | llama-server | 1 / 8 | 1.2 / 2.2 | 0.827 / 3.377 | 11.0 GiB |
| fdem-4b GGUF Q8_0 | RTX 5090 | llama-server | 1 / 8 | 1.3 / 2.0 | 0.728 / 3.512 | 10.2 GiB |
| fdem-4b GGUF Q4_K_M | RTX 5090 | llama-server | 1 / 8 | 1.4 / 2.0 | 0.655 / 3.744 | 8.5 GiB |
| fdem-9b MLX 4-bit | Mac mini M4（16 GB） | mlx-vlm 0.7.9 | 1 | 0.05 | 21.0（平均） | 8.1 GiB |
| fdem-4b MLX 4-bit / 8-bit | Mac mini M4（16 GB） | mlx-vlm 0.7.9 | 1 | 0.10 / 0.08 | 10.4 / 12.1（平均） | 5.2 / 7.2 GiB |

### <a id="one-field-list-over-many-documents"></a>同一份欄位清單跑很多文件

用同一份欄位清單讀的文件，例如同一種發票格式的一整個資料夾，prompt 的開頭都一樣：fdem 的指示，fdem-4b 還加上欄位清單。vLLM 可以跳過重算這段開頭，但在以 Qwen3.5 為 base model 的模型上，要兩個伺服器參數都打開、而且這段開頭先單獨送過一次，才能整段跳過。`examples/serve_vllm.sh` 設好了這兩個參數，fdem 第一次看到某份欄位清單時也會先單獨送出開頭（一個短請求，只輸出 1 個 token）。

下表是同時 32 個請求、一張 RTX 5090、vLLM 0.33.0 開 MTP 時的每秒文件數。「不開 cache」是 `--no-enable-prefix-caching`；「開 cache」是 `--enable-prefix-caching --prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint`，並先送出共用的開頭。NuExtract3 也用同樣的伺服器設定和同樣的預熱，但它自己的 client 不會做預熱。這幾批文件都來自保留的那一半。

<!-- from: benchmark/speed/cache-20261128.json, RTX 5090, 2026-11-28 (cells off/cold-32 and fine/primer-32) -->
| 這批文件 | fdem-9b | fdem-4b | fdem-4b FP8 | NuExtract3 |
|---|---|---|---|---|
| 30 張英文收據文字（OCR），6 個欄位 | 6.7 → 12.3 (1.84x) | 21.7 → 32.3 (1.49x) | 28.0 → 38.6 (1.38x) | 27.2 → 31.5 (1.16x) |
| 121 張日文收據文字，4 個欄位 | 7.7 → 13.0 (1.68x) | 28.2 → 40.1 (1.42x) | 36.7 → 49.6 (1.35x) | 38.5 → 39.6 (1.03x) |
| 30 份 Companies House 申報文件，15 個欄位（prompt 有 2,800 到 3,800 個 token） | 2.2 → 2.5 (1.15x) | 4.7 → 5.6 (1.19x) | 5.9 → 7.0 (1.17x) | 5.0 → 5.5 (1.10x) |
| 30 張英文收據頁面圖片，6 個欄位 | 1.7 → 1.9 (1.12x) | 3.4 → 3.4 (1.00x) | 4.0 → 3.9 (0.99x) | 3.5 → 3.4 (0.97x) |

![同一份欄位清單、30 張收據文字、一張 RTX 5090 上每秒處理的文件數：fdem-9b 不開 cache 6.7、開 cache 12.3；fdem-4b 21.7 和 32.3；NuExtract3 27.2 和 31.5](images/cache-speed-zh.svg)

加速幅度為什麼不同：

- **共用的開頭越長，加速越多。** 英文收據上，fdem-9b 的共用開頭是 prompt 中位數 1,515 個 token 裡的 1,025 個（它的指示放在文件前面），fdem-4b 是 749 個裡的 449 個（指示和欄位清單），NuExtract3 是 500 個裡的 196 個。cache 重用的 token 比例：60%、58% 和 36%。
- **長文件和頁面圖片加速不多。** 大部分時間花在文件和答案上。有頁面圖片時，prompt 中位數變成 4,348 個 token（fdem-4b）和 5,114 個（fdem-9b），共用的開頭只占十分之一到五分之一。
- **沒有那兩個額外參數，短的開頭不會被重用。** 只開 `--enable-prefix-caching` 時，vLLM 每 576 個 token 才存一次 Qwen3.5 循環層的狀態：fdem-9b 在兩批收據上仍快了 1.40x 和 1.55x，而開頭不到 576 個 token 的 fdem-4b 和 NuExtract3 什麼都沒重用，還慢了 3 到 6%。
- **先單獨送第一份文件沒有幫助。** 跑完的請求不會在共用開頭的結尾留下可重用的狀態，所以先跑一份文件、再送其他文件，在 28 組文件批次和設定的組合裡，有 26 組比全部一起送還慢，最多慢 15%。所以 fdem 改成單獨送出共用的開頭。
- **答案幾乎不變。** 每種 cache 設定下，一批文件裡有任何答案跟不開 cache 時不同的，只有 0 到 2 份（fdem-4b FP8 是 0 到 5 份）。不開 cache、一個一個送同樣的請求，因為 GPU 加總數字的順序不同，本來就會有 0 到 2 份不同。

直接透過 fdem 跑，用同一張 GPU 和 `examples/serve_vllm.sh`。這些數字包括 fdem 對每份文件做的事（組 prompt、檢查和轉換答案）。「不預熱」是同一台伺服器、只關掉 fdem 的預熱請求，不是上面那個不開 cache 的伺服器：

<!-- from: final checks on the release machine, 2026-11-28; data in benchmark/speed/library-cache-20261128.json -->
| 透過 fdem | fdem-4b 不預熱 | fdem-4b 預熱 | fdem-9b 不預熱 | fdem-9b 預熱 |
|---|---|---|---|---|
| `extract_many`，30 張英文收據（每秒文件數） | 20.4 | 27.5 (1.35x) | 9.3 | 10.9 (1.16x) |
| `extract_many`，121 張日文收據（每秒文件數） | 26.9 | 40.0 (1.49x) | 11.9 | 12.8 (1.08x) |
| HTTP API，同時 32 個請求，同樣的兩批 | 沒有量 | 26.9 和 39.7 | 沒有量 | 11.0 和 11.9 |
| 一次一個請求，每張收據秒數中位數（英文 / 日文） | 0.237 / 0.159 | 0.272 / 0.186 | 0.413 / 0.268 | 0.415 / 0.264 |

fdem-9b 在這裡加速較少，因為不預熱時它就已經重用了 1,025 個共用 token 中的 576 個。請求同時進行時 cache 才有幫助，一次只送一個請求不會變快（最後一列）：預熱後 fdem-4b 慢了約 15%，fdem-9b 差不多。如果永遠一次只送一個請求，啟動 vLLM 時不要加 `--prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint`。

全部 144 組量測（每批文件的四種送法、延遲百分位數、cache 重用的 token 比例、每批的文件 id 和欄位清單）都在 [benchmark/speed/cache-20261128.json](../benchmark/speed/cache-20261128.json)；透過 fdem 的數字在 [benchmark/speed/library-cache-20261128.json](../benchmark/speed/library-cache-20261128.json)。

## <a id="what-the-sets-cover"></a>考卷涵蓋的範圍

中文考卷是文章閱讀問題，沒有沒寫的欄位。日文考卷是以文字給的收據。中文的頁面圖片在真實使用情境集裡（25 份中的 11 份），日文文件全部是文字。

## <a id="reproduce"></a>重現

重算存好的答案的分數（不需要 GPU）：

```bash
python benchmark/score.py                                          # held-back half
python benchmark/score.py --data benchmark/data/real-usage.jsonl   # real-usage set
```

重跑一個 fdem 模型（頁面圖片要先解開圖片 zip，見 [benchmark/README.zh-TW.md](../benchmark/README.zh-TW.md#page-images)）：

```bash
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh &
until curl -sf localhost:8000/v1/health >/dev/null; do sleep 5; done   # wait until it is ready
python benchmark/run.py fdem-9b fdem-9b.jsonl --vllm-url http://127.0.0.1:8091
python benchmark/run.py fdem-9b fdem-9b-real.jsonl --vllm-url http://127.0.0.1:8091 --data benchmark/data/real-usage.jsonl
python benchmark/score.py fdem-9b.jsonl
python benchmark/score.py --data benchmark/data/real-usage.jsonl fdem-9b-real.jsonl
```

重跑的結果可能在少數欄位跟存好的答案不同：那些欄位上，模型前兩名的選擇幾乎一樣高，而批次處理會讓運算結果有細微差異。新出現、跟標準答案不一致的答案會顯示為 `unreviewed`，比較之前要先判定。比較用的模型：[benchmark/baselines/README.zh-TW.md](../benchmark/baselines/README.zh-TW.md)。
