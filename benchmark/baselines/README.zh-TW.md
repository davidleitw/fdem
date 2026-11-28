[English](README.md) | **中文**

# <a id="baseline-runners"></a>比較模型的執行程式

這些腳本照公布成績時的方式，重跑 `benchmark/answers/` 裡每個比較用的模型。每個腳本讀公開的資料列（`benchmark/data/*.jsonl`，圖片在 `benchmark/images/` 底下），寫出 `benchmark/score.py` 可以直接計分的答案檔。fdem 模型有自己的執行程式 `benchmark/run.py`。

它們重現原本的請求和原本的輸出解析。原本的執行有特殊之處的，腳本也照樣保留，並列在這一頁。

## <a id="summary"></a>摘要

| 模型 | 推論引擎 | 圖片列的輸入 | Prompt | 解碼 | 可重現 |
|---|---|---|---|---|---|
| `qwen3.5-4b`, `qwen3.5-9b` | vLLM 0.33.0 | 頁面圖片 | fdem-9b 的（`general-v7-en`） | 貪婪解碼 | 可以，除了批次造成的差異 |
| `nuextract3` | vLLM 0.33.0（英文）、Transformers（中文、日文） | 頁面圖片 | 開發者的模板 | temperature 0.2 | 英文：固定隨機種子。中文、日文：沒有隨機種子 |
| `gemma-4-e4b` | vLLM 0.33.0（英文）、Transformers（中文、日文） | 頁面圖片，放在文字前面 | `general-v7-en` | 貪婪解碼 | 可以，除了批次造成的差異 |
| `gemma-4-31b` | llama.cpp `llama-server`, Q4_0 GGUF | OCR 文字 | `general-v7-en` | 貪婪解碼 | 可以，除了批次造成的差異 |
| `llm-jp-4.1-8b` | Transformers | OCR 文字 | `general-v7-en`，reasoning 設 low | 貪婪解碼，最多 4,096 個 token | 可以，除了批次造成的差異 |
| `granite-4.2-8b` | Transformers | OCR 文字 | `general-v7-en` | 貪婪解碼 | 可以，除了批次造成的差異 |
| `lfm2-1.2b-extract` | Transformers | OCR 文字 | 開發者的 system prompt | 貪婪解碼 | 可以，除了批次造成的差異 |
| `gliner2.5-multi` | gliner2 | OCR 文字 | 欄位標籤 | 片段分數 | 可以 |
| `clairic` | Cloudflare Workers AI API | OCR 文字 | API 的欄位格式 | 服務商的 | 不行 |
| `claude-haiku`, `claude-sonnet` | Anthropic Messages API | 頁面圖片 | `general-v7-en` | 服務商的預設值 | 不行 |
| `gpt-6-luna` | OpenAI Chat Completions API | 頁面圖片 | `general-v7-en` | 服務商的預設值 | 不行 |

「圖片列」是保留的那一半中附頁面圖片的 313 份文件（receipts、extractbench、forms、varex）。文字列（companies-house、drcd、jawildtext）每個模型都拿到文字。「OCR 文字」表示模型拿到的是該列的 `state`，不是圖片；這些模型比的是讀文字，不是讀頁面。

所有本機執行都用一張 NVIDIA RTX 5090（32 GB）和 Python 3.12。

## <a id="files"></a>檔案

| 檔案 | 做什麼 |
|---|---|
| `run_server.py` | 透過相容 OpenAI 的伺服器跑的模型：vLLM 上的 Qwen base model、NuExtract3 和 Gemma 4 E4B，llama-server 上的 Gemma 4 31B。 |
| `run_transformers.py` | 在同一個程序裡用 Transformers 跑的模型：llm-jp、Granite、LFM2，以及中文和日文的 NuExtract3 和 Gemma 4 E4B。 |
| `run_gliner.py` | GLiNER2.5-multi。 |
| `run_hosted.py` | 透過 HTTP 呼叫 Claude Haiku、Claude Sonnet、GPT-6 Luna 和 Clairic。 |
| `common.py` | 各執行程式共用的部分：固定的模型版本、讀取資料列、解析輸出，以及寫出答案行。 |

prompt 來自 `fdem` 套件（`fdem.extract`：`general-v7-en` prompt、`neutralize`、`build_messages`、`build_image_messages`、`parse_answer`），所以 prompt 文字跟 fdem-9b 用的完全一樣。

## <a id="setup"></a>安裝

所有指令都在 repo 的根目錄執行。

```bash
pip install -e .                                   # fdem itself: prompts and the parser
cd benchmark && curl -LO https://github.com/davidleitw/fdem/releases/download/v0.1.0/fdem-benchmark-images.zip \
  && unzip -q fdem-benchmark-images.zip && cd ..   # page images, only for runs that send images
EN=receipts,extractbench,forms,varex,companies-house
```

推論引擎（想要的話，可以各自裝在獨立的環境）：

- vLLM：`pip install vllm==0.33.0`。伺服器執行時設了 `VLLM_USE_FLASHINFER_SAMPLER=0`。
- Transformers：`pip install torch==2.14.1 transformers==5.20.2 accelerate==1.15.0`。這些是當時執行環境的 lock 檔裡的版本；執行本身沒有記錄版本。
- llama.cpp：tag `v0.9.0`，用 `cmake -S . -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=120 -DLLAMA_CURL=OFF && cmake --build build --target llama-server` 建置。
- GLiNER：在另一個環境裡 `pip install "gliner2[local]==2.1.0"`。那個環境不需要安裝 fdem，改成在 repo 根目錄用 `PYTHONPATH=.` 執行。

## <a id="output"></a>輸出

每一行是 `{"id", "answers", "raw"}`：

- `answers`：每個標準答案欄位一個值。空字串或空清單寫成 null，跟公布的檔案一樣。
- `raw`：解析之前的模型輸出。一般是回應文字，llm-jp 是完整解碼的文字，GLiNER 是片段清單，Clairic 是 API 回傳的答案物件。`score.py` 不看這個欄位。
- 有 `error` 的行，是生成最終失敗的文件（只有 Transformers 會有），它的答案全部是 null。

每個執行程式都會跳過輸出檔裡已經有的文件。伺服器或 API 請求失敗時不會寫入，執行程式以狀態碼 1 結束；再跑一次同樣的指令就會重試那些文件。`score.py` 會默默略過沒有答案行的文件，所以計分前先確認檔案有 933 行。

```bash
wc -l qwen3.5-9b.jsonl                 # 933
python benchmark/score.py qwen3.5-9b.jsonl
```

## <a id="what-the-runners-do-the-same-for-every-model"></a>每個模型都一樣的做法

- 欄位以 `json.dumps(fields, ensure_ascii=False)` 送出，照資料列裡的順序。
- 圖片和文字都不縮放、不截斷。
- 文字解析最後都交給 `fdem.extract.parse_answer`。輸出不是 JSON 物件時，全部是 null。缺少或型別不對的欄位是 null。
- 所有模型都不做來源核對（API 的 `ground` 步驟）。

## <a id="models"></a>模型

### qwen3.5-4b, qwen3.5-9b

fdem 據以 fine-tune 的 base model，用 fdem-9b 的 prompt 問。

- 模型：`Qwen/Qwen3.5-4B`，版本 `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`；`Qwen/Qwen3.5-9B`，版本 `c202236235762e1c871ad0ccb60c8ee5ba337b9a`。
- 推論引擎：vLLM 0.33.0，同時 16 個請求。
- 輸入：圖片列只給頁面圖片，文字列給文字。
- Prompt：system = `general-v7-en` 的 system prompt。文字列：user = `"Material:\n{text}\n\nfields:\n{fields}"`，只有文字會經過 `neutralize`。圖片列：不附文字的 `build_image_messages`：`[text "Material:\n", image, text "\n\nfields:\n{fields}"]`。
- 解碼：temperature 0，最多 1,024 個新 token，`chat_template_kwargs {"enable_thinking": false}`，`skip_special_tokens`。執行時也為了分析要了 `logprobs`（前 20 名），這不會改變答案。沒有隨機種子，也沒有限定 JSON 格式的生成（guided JSON）。
- 解析：直接對原始文字跑 `parse_answer`。不移除程式碼區塊標記或思考區塊：用程式碼區塊標記包起來的答案不是 JSON，算成全部 null，跟公布的執行一樣。
- 執行日期：英文 2026-11-15，中文和日文 2026-11-16。

```bash
MODEL=$(hf download Qwen/Qwen3.5-9B --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a)   # prints the local folder
VLLM_USE_FLASHINFER_SAMPLER=0 vllm serve $MODEL --served-model-name base-9b --host 127.0.0.1 --port 8091 --dtype bfloat16 --max-model-len 16384 --max-num-seqs 32 \
  --gpu-memory-utilization 0.9 --limit-mm-per-prompt '{"image": 1, "video": 0}' --chat-template-content-format openai \
  --generation-config vllm --enable-prefix-caching --enable-prompt-tokens-details
python benchmark/baselines/run_server.py qwen3.5-9b qwen3.5-9b.jsonl
```

4B 的話，改用 `Qwen/Qwen3.5-4B`、它的版本和 `--served-model-name base-4b`。公布的執行也是這樣跑下載下來的資料夾。英文執行的伺服器指令有存下來；中文和日文的執行由同一段程式啟動，但指令沒有存下來。

### nuextract3

專門做擷取的模型，用它開發者的格式問。

- 模型：`numind/NuExtract3`，版本 `c99dc8f5641b866aa0192b6ea78f84bf9f3535f1`。
- 推論引擎：英文在 vLLM 0.33.0 上（同時 16 個）；中文和日文在 Transformers 上（bfloat16，每批最多 8 個）。
- 輸入：圖片列只給頁面圖片，文字列給文字。
- Prompt：文件是唯一的 user 訊息（經過 `neutralize` 的文字，或 `[image]`）。沒有 system prompt。chat template 參數：`template` = JSON 格式的 `{"field": "verbatim-string" | "number" | "date" | ["item type"]}`；`instructions` = 每個有 instructions 的欄位一行 `name: instructions`，沒有的話是 null；`enable_thinking` = false。
- 解碼：開發者指定的 temperature 0.2。vLLM：`top_p 1.0, top_k -1, seed 20261108`，最多 1,024 個 token。Transformers：`do_sample=True, temperature 0.2, top_p 1.0, top_k 0`，最多 1,024 個 token，沒有隨機種子。
- 解析：先移除空的思考區塊，再移除外層的一組 ``` 標記，然後 `parse_answer`。
- 執行日期：英文 2026-11-15，中文和日文 2026-11-06。
- DRCD 把每個問題放在欄位的 instructions 裡；NuExtract3 在 948 個 DRCD 欄位中答對 1 個。

```bash
MODEL=$(hf download numind/NuExtract3 --revision c99dc8f5641b866aa0192b6ea78f84bf9f3535f1)
VLLM_USE_FLASHINFER_SAMPLER=0 vllm serve $MODEL --served-model-name nuextract3 --host 127.0.0.1 --port 8091 --dtype bfloat16 --max-model-len 32768 --max-num-seqs 16 \
  --gpu-memory-utilization 0.9 --limit-mm-per-prompt '{"image": 1, "video": 0}' --chat-template-content-format openai \
  --generation-config vllm
python benchmark/baselines/run_server.py nuextract3 nuextract3.jsonl --parts $EN
# stop the server, then on the same GPU:
python benchmark/baselines/run_transformers.py nuextract3 nuextract3.jsonl --parts drcd,jawildtext
```

這台伺服器沒有開 prefix cache，跟其他的不同。

### gemma-4-e4b

- 模型：`google/gemma-4-E4B-it`，版本 `4ecc2ba63bcac23ba4a767fc87025b1450f84c9c`。
- 推論引擎：英文在 vLLM 0.33.0 上（同時 16 個）；中文和日文在 Transformers 上（`AutoModelForMultimodalLM`，bfloat16，每批最多 8 個）。
- 輸入：圖片列只給頁面圖片，文字列給文字。
- Prompt：`general-v7-en`。文字列：`build_messages`（整個 user 訊息都經過 `neutralize`）。圖片列的排列跟 Qwen 不同：圖片放最前面，文字保留一行空的 Material，`[image, text "Material:\n\n\nfields:\n{fields}"]`。
- 解碼：temperature 0，最多 1,024 個 token，`enable_thinking` 設 false。
- 解析：先移除空的 think 或 thought 區塊，再移除一組 ``` 標記，然後 `parse_answer`。
- 執行日期：英文 2026-11-15，中文和日文 2026-11-06。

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

- 模型：`google/gemma-4-31B-it-qat-q4_0-gguf`，版本 `59dde24573e7e61570dba08b18a2e1fe246955ed`，檔案 `gemma-4-31B_q4_0-it.gguf`（開發者用量化感知訓練做的 Q4_0）。
- 推論引擎：llama.cpp `llama-server`，tag `v0.9.0`，`-ngl 999 -c 32768 -np 4 --jinja`，同時 4 個請求。
- 輸入：每一列都給文字，圖片列也是（OCR 文字）。
- Prompt：用 `general-v7-en` 的 `build_messages`。因為 GGUF repo 裡沒有 tokenizer，`neutralize` 用 Gemma 4 E4B 的 tokenizer（詞彙表相同）。
- 請求：`{"messages", "temperature": 0, "max_tokens": 1024, "chat_template_kwargs": {"enable_thinking": false}}`。其他取樣設定都用 llama-server 的預設值。
- 解析：同 Gemma 4 E4B。
- 執行日期：英文 2026-11-16，中文和日文 2026-11-06。

```bash
hf download google/gemma-4-31B-it-qat-q4_0-gguf gemma-4-31B_q4_0-it.gguf \
  --revision 59dde24573e7e61570dba08b18a2e1fe246955ed --local-dir gguf
llama.cpp/build/bin/llama-server -m gguf/gemma-4-31B_q4_0-it.gguf -ngl 999 -c 32768 -np 4 --jinja --host 127.0.0.1 --port 8089
python benchmark/baselines/run_server.py gemma-4-31b gemma-4-31b.jsonl
```

用 `-np 4` 時，每個請求分到四分之一的 context，也就是 8,192 個 token。英文執行時，有一份約 8,400 個 token 的文件被拒絕（HTTP 400），執行停在 343 份中的第 314 份。最後 29 份英文文件接著用 `-np 1`、同時 1 個請求跑完。要照做的話，第一輪之後用 `-np 1` 和 `--concurrency 1` 重跑，執行程式會跳過已經答過的文件。想一次跑完，就從一開始用 `-np 1`（或更大的 `-c`）啟動伺服器；答案可能因為批次處理而跟公布的檔案有些微不同。

### llm-jp-4.1-8b

- 模型：`llm-jp/llm-jp-4.1-8b-thinking`，版本 `7c19bc90e49b717381e4f474ee95964c05217a28`。它的 tokenizer 需要 `trust_remote_code=True`。
- 推論引擎：Transformers，bfloat16，每批最多 8 個。
- 輸入：每一列都給文字（圖片列給 OCR 文字）。
- Prompt：用 `general-v7-en` 的 `build_messages`，chat template 設 `reasoning_effort="low"`。這個模型沒有關閉思考模式的開關。
- 解碼：貪婪解碼，最多 4,096 個新 token（思考需要空間），解碼時保留特殊 token。
- 解析：取最後一個 `<|channel|>final<|message|>` 之後的文字（沒有的話是空的），再移除思考區塊和程式碼區塊標記，然後 `parse_answer`。
- 執行日期：英文 2026-11-16，中文和日文 2026-11-06。

```bash
python benchmark/baselines/run_transformers.py llm-jp-4.1-8b llm-jp-4.1-8b.jsonl
```

### granite-4.2-8b

- 模型：`ibm-granite/granite-4.2-8b`，版本 `a7042144125ce5ae64f89610e8289647fc000b9a`。
- 推論引擎：Transformers，bfloat16，每批最多 8 個。
- 輸入：每一列都給文字（圖片列給 OCR 文字）。
- Prompt：用 `general-v7-en` 的 `build_messages`，`enable_thinking` 設 false。
- 解碼：貪婪解碼，最多 1,024 個 token。
- 解析：移除思考區塊和程式碼區塊標記，然後 `parse_answer`。文件沒寫的欄位，Granite 有時會回答 `""`，這會寫成 null。
- 執行日期：英文 2026-11-16，中文和日文 2026-11-06。

```bash
python benchmark/baselines/run_transformers.py granite-4.2-8b granite-4.2-8b.jsonl
```

### lfm2-1.2b-extract

- 模型：`LiquidAI/LFM2-1.2B-Extract`，版本 `e68bdd9af162cfca7d806b456a7a56406e6194fa`。
- 推論引擎：Transformers，bfloat16，每批最多 8 個。
- 輸入：每一列都給文字（圖片列給 OCR 文字）。
- Prompt：開發者的格式。System = `"Identify and extract information matching the following schema.\nReturn data as a JSON object. Missing data should be omitted.\n\n"`，後面每個欄位一行 `name: instructions`（沒有 instructions 的欄位只寫 `name:`）。User = 經過 `neutralize` 的文字。
- 解碼：貪婪解碼，最多 1,024 個 token。
- 解析：移除思考區塊和程式碼區塊標記；然後在數字欄位（和數字清單）裡，字串取它的第一個數字（`"¥3,890"` → 3890）；然後 `parse_answer`。模型沒列出的欄位是 null。
- 執行日期：英文 2026-11-16，中文和日文 2026-11-06。

```bash
python benchmark/baselines/run_transformers.py lfm2-1.2b-extract lfm2-1.2b-extract.jsonl
```

### gliner2.5-multi

- 模型：`fastino/gliner2.5-multi-v1`，版本 `7b005274e82da37dcf1f5fd9d6a2ef413c6a004c`。
- 推論引擎：`gliner2[local]==2.1.0`（安裝的版本；執行時沒有記錄），`AutoExtractor`，在 GPU 上跑。
- 輸入：每一列都給文字（圖片列給 OCR 文字）。
- 請求：標籤是 `{name: instructions, or the name when there are none}`；以預設門檻呼叫 `extract_entities_long(text, labels, include_confidence=True, include_spans=True)`。
- 從片段取答案：清單欄位依閱讀順序取所有片段的文字（沒有的話是 null）；其他欄位取 confidence 最高的片段；數字欄位取那個片段裡的第一個數字。結果再跟其他模型一樣經過 `parse_answer`。
- 執行日期：英文 2026-11-16，中文和日文 2026-11-06。

```bash
PYTHONPATH=. /path/to/gliner-env/bin/python benchmark/baselines/run_gliner.py gliner2.5-multi.jsonl
```

### clairic

Cloudflare 的線上擷取 API。

- 模型：`@cf/cloudflare/clairic`。`POST https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/ai/run/@cf/cloudflare/clairic`，bearer `$CLOUDFLARE_API_TOKEN`。
- 輸入：每一列都給文字（圖片列給 OCR 文字）。
- 請求：`{"model": "clairic", "state": text, "fields": {name: schema}}`，所有欄位放在同一個請求。schema：`{"type"}`，清單加 `"items"`（預設 `"text"`），欄位有 instructions 時加 `"instructions"`，duration 加 `"unit"`（標準答案的最小單位）和 `"decimals": 2`。API 不收的欄位型別（清單裡的時間、時長和日期時間，以及表格）會被拿掉，列在 `skipped_fields`；保留的那一半沒有這種欄位。
- API 不接受的欄位名稱（它只收 `[A-Za-z_][A-Za-z0-9_.-]{0,63}`）會改名（`"Application date"` → `"Application_date"`），答案再對應回原名。保留的那一半有 330 個 forms 欄位和 111 個 companies-house 欄位這樣處理，全都在 2026-11-12 的執行裡。
- 解析：API 回傳 `{name: {"value", ...}}`。每個值都改寫成 benchmark 的寫法：沒有小數部分的浮點數變整數，時間去掉 `:00` 秒，時長變成 ISO 8601。**這個改寫會參考標準答案。** 標準答案沒寫年份、而 ISO 日期的月和日跟它相同時，改成那個標準答案；標準答案是有兩種讀法的數字日期（`5/8/2024`），而 ISO 日期是其中一種讀法時，也改成那個標準答案。長度跟標準答案相同的時長，改成標準答案的字串。這個改寫只消除寫法上的差異，所以只可能提高 Clairic 的分數。在保留的英文文件上，參考標準答案的部分改了 3,175 個答案中的 3 個，全都是日期。
- 重試：遇到 HTTP 429、5xx 和網路錯誤時最多試 4 次，逾時 180 秒，同時 4 個請求。
- 執行日期：varex、drcd 和 jawildtext 是 2026-11-06；receipts、extractbench、forms 和 companies-house 是 2026-11-12。

```bash
export CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=...
python benchmark/baselines/run_hosted.py clairic clairic.jsonl
```

原本的執行把文件打亂順序送出，這樣因為每日免費額度用完而中斷時，跑完的部分就是隨機樣本。順序不影響答案，所以執行程式照檔案順序送。

### claude-haiku, claude-sonnet, gpt-6-luna

線上的通用模型，用 fdem-9b 的 prompt 問。

- 模型和設定：
  - `claude-haiku-5-5`：`POST https://api.anthropic.com/v1/messages`，`anthropic-version: 2026-10-21`，`max_tokens` 8192，`thinking {"type": "disabled"}`。
  - `claude-sonnet-5-5`：同上，但用 `thinking {"type": "between_tools"}`，因為 Sonnet 不接受 `"disabled"`。
  - `gpt-6-luna`：`POST https://api.openai.com/v1/chat/completions`，`reasoning_effort "none"`，`response_format {"type": "json_object"}`，`max_completion_tokens` 8192。
  - 不送 temperature 或其他取樣設定，用服務商的預設值。
- 輸入：圖片列只給頁面圖片（Claude：base64 的 `image` 區塊，base64 最多 5 MB；GPT：`image_url` data URI，`"detail": "high"`），文字列給文字。不縮放。
- Prompt：`general-v7-en` 的 system prompt。文字列：user = `"Material:\n{text}\n\nfields:\n{fields}"`，**不經過** `neutralize`（它需要 tokenizer，這些 API 沒有提供）。圖片列：`[text "Material:\n", image, text "\n\nfields:\n{fields}"]`。
- 解析：移除一組 ``` 標記，然後 `parse_answer`。Claude 只讀文字區塊。
- 重試：遇到 HTTP 429、5xx 和網路錯誤時最多試 5 次，中間等 10、20、40 和 80 秒；逾時 300 秒；同時 4 個請求。
- 執行日期：drcd 和 jawildtext 是 2026-11-06（Haiku、Luna）和 2026-11-07（Sonnet）。receipts、extractbench、forms、companies-house 和 varex 的其中 55 份是 2026-11-12（extractbench 的前 10 頁來自 2026-11-11 的試跑）。varex 其餘 145 份是 2026-11-16。

```bash
export CLAUDE_API_KEY=...          # claude-haiku, claude-sonnet
export OPENAI_API_KEY=...          # gpt-6-luna
python benchmark/baselines/run_hosted.py claude-haiku claude-haiku.jsonl
```

Claude Sonnet 是在看過 drcd、jawildtext 和 varex 的第一批成績之後才加入比較的。它也是 `verdicts.jsonl` 背後的審查者之一。

## <a id="what-reproduces-exactly-and-what-does-not"></a>哪些能完全重現、哪些不能

執行程式都跟公布時執行的程式碼和紀錄比對過：

- 保留的那一半的每份文件、每個模型，執行程式組出的請求（訊息、chat template 參數、請求內容，或 Transformers 組好的 prompt）都跟原本的程式組出的相同。
- 把原本執行存下的輸出交給執行程式的解析，得到的答案檔跟公布的完全一樣：13 個模型每個都是 933 份中的 933 份。

重跑時還可能不同的地方：

| 情況 | 影響 |
|---|---|
| 本機貪婪解碼的執行（Qwen、Gemma 4、llm-jp、Granite、LFM2） | 除了批次造成的差異，答案相同：同時處理的請求數、批次組成和 padding 會改變浮點數加總，偶爾會讓某個 token 不同。 |
| NuExtract3 英文（vLLM） | 抽樣解碼，每個請求固定隨機種子。在相同的 vLLM 版本和 GPU 上應該能重現。 |
| NuExtract3 中文和日文（Transformers） | 以 temperature 0.2 抽樣，沒有隨機種子。重跑會得到不同的答案。 |
| Transformers 的批次 | 原本的中文和日文執行，批次所在的檔案還各含 30 份開發用的文件，所以批次組成跟只跑保留文件的重跑不同。 |
| Gemma 4 31B 英文 | 前 314 份文件以每個 slot 8,192 個 token、同時 4 個請求執行，最後 29 份用完整的 32,768 個 token、同時 1 個請求。 |
| 線上 API（Claude、GPT、Clairic） | 服務商那端會抽樣，而且服務商可能在同一個名稱背後更新模型。預期答案會不同。 |
| Clairic | 寫法的改寫會參考標準答案，只可能提高 Clairic 的分數。 |

沒有記錄、目前不知道的引擎細節：

- Transformers 執行時安裝的 Transformers、PyTorch 和 accelerate 版本（上面的版本來自 lock 檔，不是來自執行紀錄）。
- 安裝的 gliner2 版本（要求的是 2.1.0），以及 llama.cpp 的確切建置版本（checkout 的是 tag v0.9.0）。
- Qwen base model 在 2026-11-16 中文和日文執行時，vLLM 的 `--gpu-memory-utilization` 和 `--max-num-seqs`。
- 紀錄時間用的時區；上面的日期照紀錄原樣。

## <a id="using-the-core-half"></a>使用開發用的那一半

`--data benchmark/data/core.jsonl` 在開發用的那一半上跑同樣的請求。它的 `types` 列有時間、日期時間、時長和表格：NuExtract3 的模板沒有時間和日期時間的型別，所以這些列會失敗；Clairic 則會拿掉它不收的欄位型別（`skipped_fields`）。
