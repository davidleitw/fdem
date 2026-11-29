[English](README.md) | **中文**

# FDEM benchmark

一批文件，每份都附欄位清單和標準答案（gold），加上每個模型的答案、審查者的判定和計分程式，所以每個公布的成績都能在沒有 GPU 的電腦上重算。速度數字來自計時的量測：prompt cache 的量測在 [speed/](speed/)，哪些計時資料不在這個 repo 裡，[docs/results.zh-TW.md](../docs/results.zh-TW.md#speed) 有標出來。

| 考卷 | 檔案 | 文件數 | 頁面圖片 | 有寫 / 沒寫的欄位 | 附答案的模型 |
|---|---|---|---|---|---|
| 保留的那一半 | `data/held-back.jsonl` | 933（英文 343、中文 270、日文 320） | 313 列 | 英文 2,957 / 218；中文 948 / 0；日文 1,077 / 156 | 15 個，在 `answers/` |
| 開發用的那一半 | `data/core.jsonl` | 489 | 305 列 | | 沒有公布 |
| 真實使用情境集 | `data/real-usage.jsonl` | 198（英文 140、中文 58） | 25 列 | 1,757 / 389 | 6 個，在 `answers/real-usage/` |

- **保留的那一半**：公布的成績都考這一半。fdem 沒有拿它訓練過。
- **開發用的那一半**：開發期間拿來比較各版本。你自己開發時請用這一半。
- **真實使用情境集**：人們會交給擷取模型的那類商業、法律、政府和網頁文件：發票、收據、合約、對帳單、法院文書、公告、徵才、商品頁、電子郵件。在兩個 fdem 模型都定案之後才建立。

## <a id="score"></a>計分

```bash
python benchmark/score.py                                          # held-back half, every file in answers/
python benchmark/score.py --data benchmark/data/real-usage.jsonl   # real-usage set, every file in answers/real-usage/
python benchmark/score.py my-answers.jsonl                         # your own file, same format
python benchmark/score.py --data benchmark/data/core.jsonl my-core-answers.jsonl
```

它每個語言組印一張表（英文、中文、日文；真實使用情境集算一組）：每個模型在有寫的欄位上的答對 / 答錯 / 留空、未審的答案、沒寫卻填了的欄位，以及全對的文件。

### <a id="scoring"></a>計分規則

- 標準答案有值的欄位，結果是答對、答錯、留空或未審其中之一。標準答案是 null 的欄位（文件沒寫），結果是沒填或填了。
- 答案跟標準答案或該列 `alternatives` 裡的任一個相同，就算答對。文字先經過 NFKC 正規化、大小寫和空白的統一處理再比較。數字必須是相等的數字。清單逐項比較。
- 其他填了值的答案，依 `verdicts.jsonl` 裡的判定計分：
  - `info_wrong` 算答錯。
  - `form_only`（值對、寫法不同）算答對。
  - `gold_questionable`（標準答案本身有疑問）算答對。
- 沒有判定的已填答案回報為 `unreviewed`，不會用猜的。你自己的模型會產生這種答案，需要你自己判定。
- 文件沒寫的欄位（標準答案是 null）被填了值，算成填了；除非判定是 `gold_questionable`，表示審查者懷疑文件其實有寫這個欄位，這時算成沒填。只有真實使用情境集對這種填值有判定。
- 標準答案是 null 時，不看 `alternatives`。
- 只有在 `gold` 裡有 key 的欄位才計分。保留的那一半裡，`rs-0a382dda46fe` 這一列的 `fields` 有 `tax_registration_number`，但沒有它的標準答案，所以這個欄位不計分。
- 空字串或 `{"conflict": [...]}` 這種答案算成沒填。空清單在標準答案也是空清單時算答對，其他情況算成沒填。
- 答案那一行的 `skipped_fields` 列出的欄位沒有問那個模型，不計入它的數字。
- 沒有答案行的文件不計分，所以只跑了一部分的結果，只算它答了的文件。

### <a id="verdicts"></a>判定

`verdicts.jsonl` 有 6,989 筆判定，一行一筆：

```json
{"set": "companies-house", "doc": "ch-Prod223_4346_01617396_20260331", "field": "cash_and_bank_current", "answer": 48932, "tier": "info_wrong"}
```

`set` 是該列的 `set`，`doc` 是它的 `id`，`answer` 是答案的確切值（任何 JSON 值都可以），`tier` 是 `info_wrong`、`form_only`、`gold_questionable` 其中之一。一筆判定只適用於那份文件、那個欄位上、那個確切的答案。

判定由 OpenAI Codex 和 Claude 審查者給出，他們都看不到答案是哪個模型寫的。Claude Sonnet 也是被計分的模型之一。兩位審查者意見不同時，採用比較嚴格的判定。

## <a id="real-usage-set"></a>真實使用情境集

198 份文件：英文 140 份、繁體中文 53 份、簡體中文 5 份。依領域分：商業 73 份、法律和政府 68 份、網頁文字 57 份。依來源分：

- **real**（63 份）：取自公開文件：照原樣、節錄，或拿掉了個人資料。
- **template**（75 份）：公開的空白表單或範本，為這份 benchmark 填入虛構的值。
- **generated**（60 份）：為這份 benchmark 撰寫；有列出來源的，是照著那份公開資料寫的。

每列的 `tags` 標出它的語言（`lang:`）、領域（`area:`）、情境（`scenario:`，共 31 種，例如 `supplier_invoices` 或 `court_filings`）、來源類型（`method:`）和原始格式（`format:` `pdf_text`、`html`、`email`、`image`、`pdf_scan`、`text`）。

### <a id="gold-fixes"></a>標準答案修正

這份考卷在 2026-11-27 定稿。標準答案由 Claude 模型撰寫、檢查和裁決。之後兩次檢查找出 39 處要改：6 個標準答案的值更正，33 個欄位因為兩種答案一樣說得通而不再計分。不計分的欄位還留在 `fields` 裡，但不在 `gold` 裡（例如一張收據同時印了店名和地址，而欄位要的是「店名或地點」）。

第二次檢查換了另一家的模型：OpenAI Codex（gpt-6.2-sol）依領域和語言分層隨機抽出共 45 份文件，對照文件逐一檢查這些文件全部 513 個計分欄位，標出 18 個。逐一確認後，10 個標準答案維持不變；另外 8 個欄位因為兩種答案一樣說得通而不再計分，抽樣以外另有 1 個同類型的欄位也一併移出。

資料檔已經包含所有修改。每一筆修改、原因和背後的文件文字在 [data/real-usage-changes.zh-TW.md](data/real-usage-changes.zh-TW.md)。跟修正後的標準答案不同的答案都重新盲審過，那些判定在 `verdicts.jsonl`。

### <a id="licences"></a>授權

每份文件保留自己的授權。[licenses/real-usage.zh-TW.md](licenses/real-usage.zh-TW.md) 列出每份文件的來源、授權和做過的修改，以及授權要求的聲明。摘要如下：

| 授權 | 文件數 |
|---|---|
| CC0 1.0（大多是為這份 benchmark 寫的文件） | 65 |
| 美國聯邦政府著作，公有領域 | 41 |
| Taiwan Open Government Data License 1.0 | 35 |
| CC BY 4.0 | 21 |
| UK Open Government Licence v3.0 | 10 |
| MIT（填好的 HTML 範本） | 8 |
| SEC EDGAR 公開申報文件 | 8 |
| CC BY-SA 3.0 / 4.0 | 4 |
| 其他（各一份：New Zealand Crown copyright、Open Government Licence – Canada、EEAS 範本、台中市政府網站、不受著作權保護的台灣和中國官方文件） | 6 |

## <a id="page-images"></a>頁面圖片

圖片不在 git 裡。從 [v0.1.0 release](https://github.com/davidleitw/fdem/releases/tag/v0.1.0) 下載 `fdem-benchmark-images.zip`，在這個資料夾裡解開並檢查：

```bash
cd benchmark
curl -LO https://github.com/davidleitw/fdem/releases/download/v0.1.0/fdem-benchmark-images.zip
unzip -q fdem-benchmark-images.zip        # creates images/<part>/...
shasum -a 256 -c images.sha256            # on Linux: sha256sum -c images.sha256; every line should end in OK
```

`images.sha256` 列了 622 張圖片：保留和開發用的兩半共 597 張（varex 315、forms 109、extractbench 90、receipts 83），真實使用情境集 25 張（`images/real-usage/`）。有些頁面由好幾列共用，所以保留的那一半的 313 個圖片列用了 301 張圖片。只有文字的部分（companies-house、drcd、jawildtext、types）不需要圖片。

## <a id="run-an-fdem-model"></a>跑 fdem 模型

用 `examples/serve_vllm.sh` 啟動模型。`run.py` 直接跟 port 8091 的 vLLM 溝通，不經過 port 8000 的 fdem API。然後：

```bash
python benchmark/run.py fdem-9b fdem-9b.jsonl --vllm-url http://127.0.0.1:8091
python benchmark/run.py fdem-9b fdem-9b-real.jsonl --vllm-url http://127.0.0.1:8091 --data benchmark/data/real-usage.jsonl
python benchmark/score.py fdem-9b.jsonl
```

`run.py` 送出每一列的方式，跟公布的成績一樣：

- 圖片列只送圖片，文字列送文字。
- 用貪婪解碼（每一步都選機率最高的 token）。
- prompt 版本取自模型的 `fdem.json`（fdem-9b 是 `general-v7-en`，fdem-4b 是 `general-v8-en`）。

要給 GGUF 或 MLX 版本計分，用 llama-server、Ollama 或 mlx-vlm 跑起來，再透過 fdem 的 chat backend 執行 `run.py`：

```bash
llama-server -m fdem-4b-Q4_K_M.gguf --mmproj mmproj-fdem-4b-bf16.gguf -c 16384 --jinja --port 8080 &
python benchmark/run.py fdem-4b fdem-4b-gguf-q4_k_m.jsonl --server-kind chat --chat-server-kind llama-server \
  --server-url http://127.0.0.1:8080/v1
```

第一個參數 `model_dir`（這裡是 `fdem-4b`）只需要 tokenizer 和 `fdem.json`。`--chat-server-kind` 是 `llama-server`、`ollama`、`mlx_vlm`、`lm-studio` 或 `chat`（其他相容 OpenAI 的伺服器）；伺服器列出不只一個模型時，用 `--server-model` 指定。

答案取自 API 核對來源和轉換之前，所以分數量的是模型本身。fdem-4b 的答案還會經過它 prompt 的型別約定：沒寫成型別標準格式的值，例如照抄原文寫法的日期，算成留空，雖然 API 會把它轉換好。

## <a id="add-your-own-model"></a>加入你自己的模型

1. 每份文件寫一行：`{"id": "<row id>", "answers": {"<field>": <value>, ...}}`。留空的欄位用 null。沒問你的模型的欄位，加上 `"skipped_fields": [...]`；這些欄位不計入它的數字，公布成績時應該說明。
2. 計分：`python benchmark/score.py my-model.jsonl`（真實使用情境集要加 `--data benchmark/data/real-usage.jsonl`）。
3. 在不看是哪個模型寫的情況下，判定每個 `unreviewed` 答案，並把判定照上面的格式加到 `verdicts.jsonl` 的副本後面。用 `--verdicts my-verdicts.jsonl` 再計分，直到 `Unreviewed` 是 0。

[baselines/](baselines/README.zh-TW.md) 裡比較用模型的執行程式，示範了怎麼呼叫相容 OpenAI 的伺服器、Transformers、GLiNER 和線上 API，並寫出這個格式。

## <a id="files"></a>檔案

| 路徑 | 內容 |
|---|---|
| `data/held-back.jsonl` | 保留的 933 份文件。 |
| `data/core.jsonl` | 開發用的 489 份文件。 |
| `data/real-usage.jsonl` | 真實使用情境集的 198 份文件。 |
| `data/real-usage-changes.md` | 真實使用情境集的 39 個標準答案修正。 |
| `answers/<model>.jsonl` | 保留的每份文件一行：`{"id", "answers"}`。 |
| `answers/real-usage/<model>.jsonl` | 真實使用情境集的答案，格式相同；有欄位沒問那個模型時附 `skipped_fields`。 |
| `answers/variants/<model>-<variant>.jsonl`, `answers/real-usage/variants/<model>-<variant>.jsonl` | 壓縮版本的答案，`<variant>` 是 `fp8`、`gguf-q8_0`、`gguf-q4_k_m`、`mlx-4bit`、`mlx-8bit` 其中之一。`score.py` 預設不讀這個資料夾，要自己傳入檔案。 |
| `verdicts.jsonl` | 兩份考卷上，跟標準答案和列出的其他可接受答案都不同的已填答案的審查判定，以及真實使用情境集上沒寫卻填了的答案的判定。 |
| `images.sha256` | 622 張頁面圖片的校驗碼。 |
| `licenses/` | 授權條文，以及真實使用情境集每份文件的來源。 |
| `score.py` | 計分程式。 |
| `run.py` | 讓 fdem 模型考一份考卷，寫出答案檔。 |
| `baselines/` | 用同樣的方式跑比較用的模型，寫出答案檔。 |

每一列有這些 key：

- `id`。
- `part`：來源，跟「來源與授權」下的表一致（真實使用情境集是 `real-usage`）。`set` 的值相同。
- `arm`：這列的輸入類型，`image`（只有頁面圖片）或 `text`。在保留的那一半，`gemma-4-31b`、`llm-jp-4.1-8b`、`granite-4.2-8b`、`lfm2-1.2b-extract`、`gliner2.5-multi` 和 `clairic` 只收文字，在圖片列上拿到的是 OCR 文字（`state`）。
- `tags`：語言、來源、情境、取得方式之類的標籤。
- `template`、`family`：只有 GOV.UK 表單列有，表示是哪張表單、屬於哪一組。
- `hard_extra`：在 `core.jsonl` 裡，標出因為較早的 9B 答錯而加進來的 63 份文件。要得到沒有偏差的估計，請排除它們。
- `image`：`benchmark/` 底下的路徑，或 null。
- `state`：文件的文字。圖片列的 `state` 是 OCR 文字，只送給只收文字的模型。
- `fields` 和 `gold`。gold 是 null 表示文件沒寫這個欄位。DRCD 列把每個問題放在欄位的 `instructions` 裡，所以不看 instructions 的模型在那裡分數接近零（NuExtract3 在 948 題中答對 1 題）。
- `alternatives`（選填）：其他也算答對的答案。

## <a id="models-in-the-answers"></a>答案裡的模型

保留的那一半（`answers/`）：

- `fdem-4b`、`fdem-9b`：這個專案。fdem-4b 和 fdem-9b 的答案來自發布的合併後 weights（vLLM 0.33.0、一張 RTX 5090），跟先前一次評測同樣模型的答案（那次的答案檔不在這個 repo 裡）相比，保留的那一半有 99.70%（fdem-4b）和 99.81%（fdem-9b）的欄位答案相同，真實使用情境集是 98.53% 和 99.50%。
- `qwen3.5-4b`、`qwen3.5-9b`：base model，用 fdem-9b 的 prompt（`general-v7-en`）問。
- `nuextract3`、`gemma-4-e4b`、`gemma-4-31b`（給文件文字）、`llm-jp-4.1-8b`、`granite-4.2-8b`、`lfm2-1.2b-extract`、`gliner2.5-multi`：其他開源模型。
- `clairic`：Cloudflare 的線上擷取 API，2026 年 11 月的預覽版，給文件文字（圖片列給 OCR 文字）。
- `claude-haiku`、`claude-sonnet`、`gpt-6-luna`：線上的通用模型。

真實使用情境集（`answers/real-usage/`）：`fdem-4b`（`general-v8-en`）、`fdem-9b`、`qwen3.5-4b` 和 `qwen3.5-9b`（`general-v7-en`）、`nuextract3`（它開發者的模板），全部在 vLLM 0.33.0 上跑，圖片列只給頁面圖片；還有 `clairic-flash`（Cloudflare 的線上服務 `@cf/cloudflare/clairic-flash`，輸入相同），198 份中有 187 份共 445 個欄位沒問它，因為它的欄位格式表達不了這些欄位。

fdem 的壓縮版本（`answers/variants/`、`answers/real-usage/variants/`）都用 `run.py` 跑：FP8 在 vLLM 0.33.0 上，GGUF 透過 llama-server、MLX 透過 mlx-vlm 0.7.9，兩者都用 `--server-kind chat`。給其中一個計分：`python benchmark/score.py benchmark/answers/variants/fdem-9b-fp8.jsonl`。

[baselines/README.zh-TW.md](baselines/README.zh-TW.md) 記錄了保留的那一半每個模型的版本、推論引擎、伺服器指令、prompt 排列和解碼設定。

## <a id="how-the-held-back-half-was-used"></a>保留的那一半怎麼用過

- fdem 沒有拿這些文件訓練過。
- 這份 benchmark 是從開發期間已經當過測試集的文件切出來的，所以在切分之前，較早版本的 9B 已經在其中很多文件上計過分。
- 每個英文集合在讀任何模型答案之前，就隨機切成開發用和保留的兩半。表單依範本切分，所以同一張表單不會同時出現在兩半裡。
- 發布的模型是從較早的 fdem 模型接著訓練來的。訓練存檔是在開發用的資料上挑的。保留的那一半用來判斷挑出的候選版本是否過關，每次判斷前都先寫下門檻，這樣讀過好幾次。所以 fdem 在保留的那一半上的成績可能稍微偏高；真實使用情境集在兩個模型都定案後才開始考，也沒用來挑訓練存檔，沒有這個問題。

## <a id="sources-and-licences"></a>來源與授權

### <a id="held-back-and-core-halves"></a>保留和開發用的兩半

| 部分 | 保留 / 開發用文件數 | 來源 | 授權 |
|---|---|---|---|
| varex | 200 / 136 | [IBM VAREX](https://huggingface.co/datasets/ibm-research/VAREX)，填入合成值的美國政府表單 | CDLA-Permissive-2.0（[條文](licenses/CDLA-Permissive-2.0.txt)） |
| extractbench | 35 / 55 | [LlamaIndex ExtractBench](https://huggingface.co/datasets/llamaindex/ExtractBench)，商業 PDF，頁面圖片 | Apache-2.0 |
| receipts | 30 / 53 | [ReceiptSense](https://huggingface.co/datasets/abdoelsayed/CORU)（CORU），由 Hugging Face 帳號 `abdoelsayed` 發布的收據照片（論文：[arXiv:2406.04493](https://arxiv.org/abs/2406.04493)）。修改：圖片未修改；欄位清單和標準答案是為這份 benchmark 寫的 | 資料卡的 metadata 寫 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。資料卡內文寫 MIT，但它連結的 LICENSE 檔在 2026-11-29 回傳 404。兩種授權都允許註明出處後再散布。查核時的資料卡版本：[b032b74](https://huggingface.co/datasets/abdoelsayed/CORU/tree/b032b74f26346da8c4c090d37079b51adbadcb6d)。 |
| forms | 48 / 61 | 英國政府表單（GOV.UK），為這份 benchmark 填入虛構的值 | Open Government Licence v3.0 |
| companies-house | 30 / 43 | 英國公司在 Companies House 公開登記簿上申報的財報，照申報原樣。來源：Companies House | Companies House 依英國 Copyright, Designs and Patents Act 1988 第 47 條，開放公開登記簿上的申報文件供公眾查閱，對這些資訊怎麼使用不設任何規定；著作權仍屬於每份文件的作者，再利用的人要自己確認第三方著作權（[Companies House 的聲明](https://www.gov.uk/government/publications/companies-house-accreditation-to-information-fair-traders-scheme/public-task-copyright-and-crown-copyright)）。 |
| types | 0 / 81 | 為這份 benchmark 寫的請求，涵蓋日期、時間、時長和清單 | Apache-2.0 |
| drcd | 270 / 30 | [DRCD](https://github.com/DRCKnowledgeTeam/DRCD)，台達研究院（台達電子）：整理、改編自中文維基百科的繁體中文文章（[版權聲明](https://github.com/DRCKnowledgeTeam/DRCD#copyright-notice-版權聲明)）。修改：把文章轉成欄位擷取的資料列，欄位清單和標準答案是為這份 benchmark 寫的 | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)。這份轉換過的副本以相同授權分享。 |
| jawildtext | 320 / 30 | [JaWildText](https://huggingface.co/datasets/llm-jp/jawildtext)，llm-jp（日文收據） | Apache-2.0。它的資料卡禁止用來辨識個人或店家、建立個人檔案，這些限制在這裡同樣適用。 |

取自公開資料集的文件照來源發布的樣子收錄，所以有些文件上印著店家電話、員工姓名或編號、訪客 Wi-Fi 資訊、電子郵件地址、機構的稅籍編號之類的資料。要求移除某份文件，請到 GitHub repo 開 [issue](https://github.com/davidleitw/fdem/issues)。

### <a id="real-usage-set-1"></a>真實使用情境集

逐份列在 [licenses/real-usage.zh-TW.md](licenses/real-usage.zh-TW.md)；摘要見上方。

每一列的授權依它的 `part`（保留和開發用的兩半），或它在 `licenses/real-usage.md` 裡的條目（真實使用情境集）。這個 repo 的 Apache-2.0 只涵蓋程式碼。本 benchmark 包含依 Open Government Licence v3.0 授權的公部門資訊（Contains public sector information licensed under the Open Government Licence v3.0）。除了列出的修改，文件都照來源釋出的樣子發布。要求移除某份文件，請開 issue。
