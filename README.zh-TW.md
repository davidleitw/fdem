<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png">
  <img alt="FDEM：讀文件、填有寫的欄位、說明沒寫的欄位" src="docs/images/banner-light.png">
</picture>

**FDEM**（Field-level Data Extraction Model，欄位資料擷取模型）從文件中擷取你指定的欄位。給它一份文件（文字、頁面圖片或 PDF 的某一頁）和欄位清單，它替每個欄位回一個值。文件沒寫的欄位回空值（null）並附上原因；沒把握時寧可留空，不亂猜。欄位名稱必須是英文，文件和答案可以是任何語言。

Hugging Face 上的模型：[fdem-4b](https://huggingface.co/davidleitw/fdem-4b)、[fdem-9b](https://huggingface.co/davidleitw/fdem-9b)。Benchmark：[fdem-benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark)。[English](README.md)

https://github.com/user-attachments/assets/c5054a24-deb2-486d-99ec-03c9faa487e0

![一個請求在 fdem 裡的流程](docs/images/flow.svg)

- **兩個 open-weight 模型。** `fdem-4b` 和 `fdem-9b`，分別從 Qwen3.5-4B 和 Qwen3.5-9B fine-tune 而來，兩個都看得懂文字和頁面圖片。
- **搭配模型使用的 HTTP 服務和 Python 函式庫。**
  - 欄位有型別：文字、數字、日期、時間、日期時間、時間長度，以及值的清單或表格列。
  - 請求裡有文字時，每個答案都會回原文比對，找不到的值會被拿掉。
  - 日期、時間、單位會統一格式。
  - 每個欄位都附上 confidence；有文字時，也附上這個值在原文的位置。
- **公開的 benchmark。** 1,422 份文件，附上每個模型的答案，以及每個跟標準答案不一致的答案的人工判定，下面每個數字都能自己重算（[benchmark/](benchmark/)）。

## 成績

Benchmark 分成兩半：開發時用來比較版本的一半（489 份），和保留到最後才計分的一半（933 份）。下表是保留那一半裡的英文文件，共 343 份，包括收據、商業文件、英國和美國政府表單、英國公司財報。要找的欄位中，文件有寫的 2,957 個，沒寫的 218 個。沒有任何模型拿這些文件訓練過；開發期間的使用情形寫在 [benchmark/README.md](benchmark/README.md#how-the-held-back-half-was-used)。

![每 100 個欄位裡，錯的或亂填的有幾個](docs/images/results.svg)

答對、答錯、留空算的是文件有寫的 2,957 個欄位；下一欄算的是沒寫的 218 個。

| 模型 | 答對 | 答錯 | 留空 | 文件沒寫卻填了 | 整份全對的文件 |
|---|---|---|---|---|---|
| **fdem-9b** | 2,878 | 24 | 55 | **5 / 218** | 282 / 343 |
| **fdem-4b** | 2,846 | 32 | 79 | **5 / 218** | 257 / 343 |
| Qwen3.5-9B（base model） | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 |
| Qwen3.5-4B（base model） | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 |
| NuExtract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 |
| *更大或付費的模型，供參考* | | | | | |
| Gemma 4 31B（只給文字） | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 |
| Claude Haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 |
| Claude Sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 |

每個模型考的是同一批文件。跟標準答案不一致的答案都經過人工判定，判定的人不知道答案是哪個模型寫的。執行 `python benchmark/score.py` 會印出全部 15 個模型的這張表，以及中文（DRCD）和日文（JaWildText）的成績。

跟 9B 以下的開源模型比：

- **強項：錯的和亂填的最少**（答錯的，加上文件沒寫卻填了的）。fdem-9b 每 100 個欄位錯或亂填 0.91 個；NuExtract3 是 1.54 個，Qwen3.5-9B base model 是 1.67 個。文件沒寫的 218 個欄位，fdem 只填了 5 個；NuExtract3 和Qwen3.5 base model 填了 19 到 39 個，Granite、LFM2、GLiNER 填了 48 到 119 個。
- **代價：比較常留空。** 沒把握的欄位它會留空，所以有寫的欄位答對的比 base model 少（9B 是 2,878 對 2,915）。每個空欄都附原因和 confidence，confidence 低的空欄值得再看一眼。
- **限制：**
  - 照片和掃描件有時會看錯字。
  - 美國政府表單裡的長段文字欄位，偶爾會把表單上印好的填寫說明當成答案。
  - 日文比較弱。fdem-9b 在日文收據的 1,077 個欄位裡錯 55 個；fdem-4b 在收據沒寫的 156 個欄位裡填了 22 個。

## 模型

| 模型 | Base model | 什麼時候選它 |
|---|---|---|
| [fdem-9b](https://huggingface.co/davidleitw/fdem-9b) | Qwen3.5-9B | 9B 以下的開源模型裡，錯的和亂填的最少 |
| [fdem-4b](https://huggingface.co/davidleitw/fdem-4b) | Qwen3.5-4B | 比較小。欄位清單放在文件前面，很多文件共用同一份欄位清單時，vLLM 可以從 cache 重用這段 |

每個模型資料夾裡都有 `fdem.json`，服務會讀它，用模型訓練時的 prompt 呼叫模型。

## 快速開始

需要：

- Python 3.12。
- 要讀圖片或要跑得快，需要 Linux、NVIDIA 顯示卡和 vLLM。公布的數字都在一張 RTX 5090（32 GB）上跑出來。更小的顯示卡沒測過；想試的話，調低 `examples/serve_vllm.sh` 裡的 `--gpu-memory-utilization` 和 `--max-num-seqs`。
- 讀 PDF 需要 Poppler（`apt install poppler-utils`）。
- 不裝 vLLM、改用 transformers 執行（`pip install ".[torch]"`）的話，只能讀文字。

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install . vllm==0.33.0                         # 公布的數字都是用 vLLM 0.33.0 量的
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM 在 :8091，fdem 服務在 :8000
```

這個腳本會啟動兩個程式：vLLM 負責執行模型；fdem 服務負責組 prompt，再檢查和轉換答案。兩個都只接受本機連線（127.0.0.1）。要讓別台機器連進來，設 `API_HOST=0.0.0.0`，並自行在前面加上存取控制。

把文件文字放在 `state`，連同要的欄位一起送出：

```bash
curl -s localhost:8000/v1/extract -H 'Content-Type: application/json' -d '{
  "state": "Invoice INV-1042 from Acme Trading Ltd.\nInvoice date: 2026-04-17\nTotal due: NT$3,480",
  "fields": {
    "invoice_number": {"type": "text"},
    "invoice_date":   {"type": "date"},
    "total_due":      {"type": "number"},
    "due_date":       {"type": "date", "instructions": "Payment due date"}
  }
}'
```

回應如下（只列出部分項目）：

```json
{
  "answers":      {"invoice_number": "INV-1042", "invoice_date": "2026-04-17", "total_due": 3480, "due_date": null},
  "null_reasons": {"due_date": "not_stated"},
  "spans":        {"invoice_number": [[8, 16]], "invoice_date": [[54, 64]], "total_due": [[79, 84]]},
  "checked":      {"invoice_number": "text", "invoice_date": "text", "total_due": "text", "due_date": "text"}
}
```

這張發票沒寫付款期限，所以 `due_date` 是空值，原因是 `not_stated`（文件沒寫）。金額 `NT$3,480` 轉成了數字 3480。`spans` 是每個值在 `state` 裡的字元位置。其他回應項目的說明在[服務介面](#服務介面)。

不想架 HTTP 服務的話，可以直接在 Python 裡呼叫：

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")          # 使用上面啟動的 vLLM（預設 http://127.0.0.1:8091）
result = extractor.extract(
    fields={"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}},
    image=Path("receipt.jpg").read_bytes(),
)
print(result["answers"], result["null_reasons"])
```

[examples/](examples/) 裡還有：

- `invoice.json`：含表格列的發票請求。
- `notice.json`：一則中文公告。「晚上8點」會回成 `20:00`；「2小時」會照請求指定的單位（小時）回成 `2`。
- `api_request.sh`：把上面的檔案送給執行中的服務，例如 `./examples/api_request.sh examples/notice.json`。
- `library_example.py`：用 Python 函式庫呼叫。

## 服務介面

`POST /v1/extract` 可以帶這些參數：

- `fields`（必填）：最多 20 個欄位，每個寫成 `{"type", "instructions"?, "items"?, "format"?, "decimals"?, "unit"?, "min_confidence"?}`。
  - `instructions`：給模型的說明。
  - `items`：清單的項目型別，或表格每一欄的定義。
  - `format`：日期時間的寫法，例如 `%d/%m/%Y`。
  - `decimals`：數字的小數位數。
  - `unit`：時間長度的單位（時間長度欄位必填）。
  - `min_confidence`：這個欄位自己的 confidence 門檻，取代最外層的設定。
- 文件（三種擇一）：
  - `state`：文字。
  - `image`：base64 編碼的 PNG、JPEG 或 WebP，可以同時附上 `state` 文字。
  - `pdf`：base64 編碼，搭配 `page`（第幾頁，從 1 開始，預設 1）和 `mode`：`text` 用 PDF 的文字層，`image` 用頁面圖片，`image_text` 兩者都給（預設）。
- `reference_date`（選填）：文件的日期，用來把「明天」「8月5日」換成完整日期。
- `min_confidence`（選填）：confidence 低於這個值的欄位改回空值。

上限：20 個欄位、20 萬個字元的文字、每張圖片或每個 PDF 24 MiB、每個請求 16,384 個 token（prompt 加答案）。

| 回應項目 | 內容 |
|---|---|
| `answers` | 每個欄位的值，已依型別轉換並統一格式。沒有可用的值就是空值。 |
| `null_reasons` | 每個空值的原因：`not_stated`（文件沒寫）、`items_removed`（清單裡每一項都被拿掉），或 `unresolved`、`dropped` 裡記錄的原因。 |
| `confidence` | 0 到 1，從模型輸出時的機率算出。適合拿來排序答案，但它不是「答對的機率」。 |
| `spans` | 每個值在 `state` 裡的字元位置（PDF 的話，是回應裡 `state` 所附的那一頁文字）。 |
| `unresolved` | 文件裡有相關內容，但無法確定是哪個值，例如前後矛盾的值、分不出月日順序的 05/03/2026、沒寫上午下午的「8點」。 |
| `inferred` | 保留在答案裡、但帶有推測成分的值，例如上午或下午、從 `reference_date` 補上的年份。 |
| `dropped` | 模型給了、但被拿掉的值，例如在原文裡找不到。 |
| `checked` | `text` 表示這個值拿原文比對過；只給圖片、沒有文字時是 `unchecked`。 |
| `model`、`usage` | 模型名稱和 prompt 版本；輸入、cache、輸出的 token 數。 |

完整規格、所有上限和錯誤碼都寫在 [fdem/serve.py](fdem/serve.py) 開頭的說明裡（英文）。

## 版本規劃

之後依序打算做（不保證）：

1. 「這格可能值得再看」的標記：用模型輸出空值的機率，標出其實可能讀得到值的空欄。
2. 減少美國政府表單和收據編號上的留空。
3. 支援 JSON Schema 格式的欄位定義、巢狀欄位，以及 Mac（MLX）版本。

## 開發

```bash
pip install -e . pytest
python -m pytest            # 不需要 GPU 或 model weights
```

## 問題回報

請開 [issue](https://github.com/davidleitw/fdem/issues)。要求移除 benchmark 裡的某份文件，也請開 issue。

## 授權

程式碼和模型 weights 都採用 Apache-2.0（[LICENSE](LICENSE)），和 Qwen3.5 base model 相同。Benchmark 的文件沿用各自來源的授權，列在 [benchmark/README.md](benchmark/README.md#sources-and-licences)。
