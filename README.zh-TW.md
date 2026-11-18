# FDEM

**FDEM（Field-level Data Extraction Model，欄位資料擷取模型）** 會從文件裡找出你要的每個欄位。文件可以是文字、頁面圖片或 PDF 的一頁。你給它文件和一份欄位清單，它每個欄位回一個值。文件沒寫的欄位，它回空值（null）並說明原因；沒把握時，它寧可留空也不亂猜。

[English](README.md)

![一個請求在 fdem 裡的流程](docs/images/flow.svg)

- **兩個開放權重的模型。** `fdem-4b` 和 `fdem-9b`，分別從 Qwen3.5-4B 和 Qwen3.5-9B 微調而來。兩個都看得懂文字和頁面圖片。
- **包在模型外面的 HTTP 服務和 Python 函式庫。**
  - 欄位有型別：文字、數字、日期、時間、日期時間、時間長度，以及值的清單或表格列。
  - 請求裡有文字時，每個答案都會拿回原文比對。
  - 日期、時間、單位會統一格式。
  - 每個欄位都附上模型的把握程度；有文字時，也附上這個值在原文的位置。
- **公開的考卷。** 1,422 份文件，附上每個模型的答案和盲審判定，下面每個數字都能自己重算（[benchmark/](benchmark/)）。

## 成績

這是考卷「保留那一半」的英文部分，共 343 份文件，包括收據、商業文件、英國和美國政府表單、英國公司財報。這些文件裡，有寫答案的欄位 2,957 個，沒寫的 218 個。沒有任何模型拿這些文件訓練過；開發過程中這些文件怎麼被用過，寫在 [benchmark/README.md](benchmark/README.md#how-the-held-back-half-was-used)。

![每 100 個欄位裡，錯的或亂填的有幾個](docs/images/results.svg)

| 模型 | 答對 | 答錯 | 留空 | 文件沒寫卻填了 | 整份全對的文件 |
|---|---|---|---|---|---|
| **fdem-9b** | 2,878 | 24 | 55 | **5 / 218** | 282 / 343 |
| **fdem-4b** | 2,846 | 32 | 79 | **5 / 218** | 257 / 343 |
| Qwen3.5-9B（原版，未訓練） | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 |
| Qwen3.5-4B（原版，未訓練） | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 |
| NuExtract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 |
| Gemma 4 31B（讀頁面文字） | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 |
| Claude Haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 |
| Claude Sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 |

每個模型考的是同一批文件。跟標準答案不一致的答案都經過盲審，審查的人不知道答案是哪個模型寫的。執行 `python benchmark/score.py` 會印出這張表，外加另外七個模型，以及中文（DRCD）和日文（JaWildText）的成績。

跟 9B 以下的開源模型比：

- **強項：錯的和亂填的最少。** fdem-9b 每 100 個欄位錯或亂填 0.91 個；NuExtract3 是 1.54 個，原版 Qwen3.5-9B 是 1.67 個。文件沒寫的 218 個欄位，fdem 只填了 5 個；NuExtract3 和原版 Qwen3.5 填了 19 到 39 個，Granite、LFM2、GLiNER 填了 48 到 119 個。
- **代價：比較常留空。** 沒把握的欄位它會留空，所以有寫的欄位答出來的比原版少（9B 是 2,878 對 2,915）。回應裡的 `null_reasons` 和 `confidence` 可以幫你找出值得再看一眼的空欄。
- **限制：**
  - 照片和掃描件有時會看錯字。
  - 美國政府表格裡的長段文字欄位，偶爾會抄成表格上印好的說明文字。
  - 日文比較弱。fdem-9b 在日文收據的 1,077 個欄位裡錯 55 個；fdem-4b 在 156 個沒寫的欄位裡填了 22 個。

## 快速開始

需要：

- Python 3.12。
- 看圖片和快速服務需要 Linux、NVIDIA 顯示卡和 vLLM。這裡的一切都在一張 RTX 5090（32 GB）上跑，`serve_vllm.sh` 會用掉它 90% 的記憶體。更小的顯示卡沒測過；想試的話，調低腳本裡的 `--gpu-memory-utilization` 和 `--max-num-seqs`。
- `MODEL_DIR` 是本機上放權重和 `fdem.json` 的資料夾。
- 讀 PDF 需要 Poppler（`apt install poppler-utils`）。
- 只用 transformers 跑（`pip install "fdem[torch] @ git+https://github.com/davidleitw/fdem"`）只能讀文字，不能看圖。

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install . vllm==0.33.0                                # 公布的成績都是用 vLLM 0.33.0 量的
MODEL_DIR=/path/to/fdem-9b ./examples/serve_vllm.sh      # vLLM 在 :8091，fdem 服務在 :8000
```

兩個服務都只聽本機（127.0.0.1）。要從別台機器連進來，設 `API_HOST=0.0.0.0`，並在前面自己加上存取控管。

送一份文件和你要的欄位：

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

模型讀對這張發票時，回應裡會有下面這幾段（其餘段落省略）：

```json
{
  "answers":      {"invoice_number": "INV-1042", "invoice_date": "2026-04-17", "total_due": 3480, "due_date": null},
  "null_reasons": {"due_date": "not_stated"},
  "spans":        {"invoice_number": [[8, 16]], "invoice_date": [[54, 64]], "total_due": [[79, 84]]},
  "checked":      {"invoice_number": "text", "invoice_date": "text", "total_due": "text", "due_date": "text"}
}
```

這張發票沒寫付款期限，所以 `due_date` 是空值，原因是 `not_stated`（文件沒寫）。金額 `NT$3,480` 轉成了數字 3480。`spans` 是每個值在原文的字元位置。

不想架 HTTP 服務的話，可以直接在 Python 裡呼叫：

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("/path/to/fdem-9b")          # 需要同一個模型的 vLLM 服務在執行
result = extractor.extract(
    fields={"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}},
    image=Path("receipt.jpg").read_bytes(),
)
print(result["answers"], result["null_reasons"])
```

[examples/](examples/) 裡還有：

- `invoice.json`：含表格列的發票請求。
- `notice.json`：一則中文公告。「晚上8點」會回成 20:00；「2小時」會照請求指定的單位（小時）回成 2。
- `library_example.py`：用 Python 函式庫呼叫。

## 服務介面

`POST /v1/extract` 收這些欄位：

- `fields`（必填）：最多 20 個欄位，每個寫成 `{"type", "instructions"?, "items"?, "format"?, "decimals"?, "unit"?, "min_confidence"?}`。
  - `instructions` 是給模型的說明。
  - `format` 指定日期時間的寫法。
  - `decimals` 指定小數位數。
  - `unit` 指定時間長度的單位。
  - `min_confidence` 只對這個欄位設把握門檻，蓋過全域的設定。
- 文件，三種給法擇一：
  - `state`：文字。
  - `image`：base64 編碼的 PNG、JPEG 或 WebP，可以同時附上 `state` 文字。
  - `pdf`：搭配 `page`（第幾頁）和 `mode`（`text` 用文字層、`image` 用頁面圖片、`image_text` 兩者都給，這是預設）。
- `reference_date`（選填）：文件的日期，用來把「明天」「8月5日」換成完整日期。
- `min_confidence`（選填）：把握低於這個值的欄位改回空值。

| 回應欄位 | 內容 |
|---|---|
| `answers` | 每個欄位的值，已轉成型別、統一格式。沒有可用的值就是空值。 |
| `null_reasons` | 每個空值的原因：`not_stated`（文件沒寫）、`items_removed`（清單裡每一項都被拿掉），或 `unresolved`、`dropped` 裡記錄的原因。 |
| `confidence` | 0 到 1，從模型自己輸出時的機率算出。適合拿來排序答案，但它不是「答對的機率」。 |
| `spans` | 每個值在原文裡的字元位置。 |
| `unresolved` | 文件裡有東西但沒辦法定案，例如前後矛盾的值、分不出月日順序的 05/03/2026、沒寫上午下午的「8點」。 |
| `inferred` | 留下了，但其實是推測出來的值，例如上午或下午、從 `reference_date` 補上的年份。 |
| `dropped` | 模型給了、但被拿掉的值，例如在原文裡找不到。 |
| `checked` | 每個欄位有沒有拿原文比對過。只有圖片、沒有文字時就無法比對。 |
| `model`、`usage` | 使用的模型和提示詞版本；輸入、快取、輸出的 token 數。 |

完整規格、所有上限和錯誤碼都寫在 [fdem/serve.py](fdem/serve.py) 開頭的說明裡。欄位名稱必須是英文（ASCII）；文件和答案可以是任何語言。

## 模型

| 模型 | 底模 | 提示詞版本 | 說明 |
|---|---|---|---|
| fdem-4b | Qwen3.5-4B | `general-v8-en` | 欄位清單放在文件前面，同一份欄位清單批次處理很多文件時，欄位清單可以從快取重用 |
| fdem-9b | Qwen3.5-9B | `general-v7-en` | 9B 以下的開源模型裡，錯的和亂填的最少 |

權重會放在 Hugging Face。每個模型資料夾裡有一個 `fdem.json`，寫明這個模型訓練時用的提示詞版本。服務啟動時會自己讀，所以不會用錯提示詞。權重採用 Apache-2.0，和 Qwen3.5 底模相同。

## 版本規劃

v0.1（現在）：

- 兩個模型。
- 服務介面和 Python 函式庫。
- 附完整答案與盲審判定的考卷。

之後依序打算做（不保證）：

1. 「這格可能值得再看」的標記：用模型自己想留空的機率，找出其實讀得到值的空欄。
2. 減少美國政府表格和收據編號上的留空。
3. 支援 JSON Schema 格式的欄位定義、巢狀欄位，以及 Mac（MLX）版本。

## 開發

```bash
pip install -e ".[torch]" pytest
python -m pytest            # 不需要 GPU 或模型權重
```

## 問題回報

請開 [issue](https://github.com/davidleitw/fdem/issues)。要求移除考卷裡的某份文件，也請開 issue。

## 授權

程式碼採用 Apache-2.0（[LICENSE](LICENSE)）。考卷文件沿用各自來源的授權，列在 [benchmark/README.md](benchmark/README.md#sources-and-licences)。
