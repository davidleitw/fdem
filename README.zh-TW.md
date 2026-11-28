<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png">
  <img alt="FDEM：讀文件、填有寫的欄位、說明沒寫的欄位" src="docs/images/banner-light.png">
</picture>

**fdem（Field-level Data Extraction Model，欄位資料擷取模型）** 從一份文件裡填出你指定的欄位。文件可以是文字、一張頁面圖片，或 PDF 的某一頁。每個欄位回一個有型別的值；文件沒寫的欄位回空值（null），並附上原因。每個值也會附上它在文字裡的位置和 confidence。這次釋出兩個模型 fdem-4b 和 fdem-9b，分別從 Qwen3.5-4B 和 Qwen3.5-9B fine-tune 而來，另外還有一個 Python 套件：它負責組出模型訓練時用的 prompt，並檢查模型的答案。

模型：[fdem-4b](https://huggingface.co/davidleitw/fdem-4b)、[fdem-9b](https://huggingface.co/davidleitw/fdem-9b)。Benchmark：[fdem-benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark)。[English](README.md)

<!-- video: the launch video is being redone; add its link here -->

![一個請求在 fdem 裡的流程](docs/images/flow.svg)

## 擅長什麼、哪裡比較弱

以下數字來自後面介紹的兩份 benchmark：保留的那一半（933 份沒拿來訓練的文件，其中英文 343 份），以及真實使用情境集（198 份商業、法律、政府和網頁文件）。「開源模型」指我們拿同一批文件考過、參數 9B 以下的 open-weight 模型。

擅長的地方：

- **文件沒寫的欄位，它會留空。** 文件沒寫、模型卻填了值的欄位數：英文保留文件 218 個裡，fdem-9b 填了 8 個、fdem-4b 填了 6 個，開源模型填了 19 到 119 個。真實使用情境集 390 個裡，fdem 分別填了 21 和 20 個，開源模型 67 到 92 個。日文收據 156 個裡，fdem 填了 7 和 8 個，開源模型 38 到 107 個（LFM2 1.2B Extract 只填 5 個，但它把 1,077 個有寫的欄位留空了 1,061 個）。
- **開源模型裡，答錯加亂填最少。** 每 100 個欄位裡的答錯數加上沒寫卻填了的數：英文保留文件上 fdem-9b 0.82、fdem-4b 1.17，接著是 NuExtract3 1.54、沒訓練過的 Qwen3.5-9B 1.67。真實使用情境集上 fdem-9b 6.36、fdem-4b 6.77，接著是沒訓練過的 Qwen3.5-9B 7.98。英文保留文件上，Claude Sonnet（0.31）和 Claude Haiku（0.76）比 fdem 更低。
- **同一份欄位清單跑大量文件很快。** fdem 先把 prompt 共同的開頭送一次，vLLM 伺服器之後每份文件都重用。30 張收據文字、一張 RTX 5090、只算 vLLM 伺服器本身，不開和開 prompt cache：fdem-4b 每秒從 21.7 份變 32.3 份，fdem-9b 從 6.7 份變 12.3 份。NuExtract3 用同樣的設定從 27.2 份變 31.5 份；fdem-4b 的 prompt 比它長一半，最後一樣快。
- **答案可以查核。** API 會回傳每個文字值在文件裡的字元位置、每個空值的原因，以及 confidence。文件文字裡找不到的值會被拿掉，列在 `dropped`。

比較弱的地方：

- **有寫的欄位，答出來的比 base model 少。** 沒訓練過的 Qwen3.5-9B 答對的有寫欄位比較多（英文保留文件 2,915 對 fdem-9b 的 2,901；真實使用情境集 1,636 對 1,608），在真實使用情境集上答錯也比較少（105 對 116）。fdem 留空的比較多，換來的是亂填少很多。
- **真實文件比保留的那一半難。** 在真實使用情境集上，fdem-9b 有寫的欄位答對 91.1%、答錯 6.6%。
- **fdem-9b 的日文。** 日文收據 1,077 個有寫的欄位，fdem-9b 答錯 48 個，比 NuExtract3（32）、Gemma 4 E4B（32）、LLM-jp-4.1 8B（36）都多；fdem-4b 答錯 25 個。沒訓練過的 Qwen3.5-9B 在這裡也錯 51 個。
- **中文閱讀題。** DRCD 948 題裡 fdem-9b 答對 917 題，是開源模型裡最多的，但少於 Gemma 4 31B（934）、Clairic 預覽版（931）、Claude Sonnet（927）和 GPT-6 Luna（926）。

## 快速開始

需要 Python 3.12 以上。PyPI 上的名稱還沒決定，所以先從 repo 安裝：

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install .
```

### 1. 啟動模型

Linux 加 NVIDIA 顯示卡，用 vLLM 跑模型（光是 fdem-9b 的 weights 就有 19.3 GB，顯示卡比較小的話看英文的 [GPU](docs/api.md#gpu) 一節）：

```bash
pip install . vllm==0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM 在 :8091，fdem 服務在 :8000
```

等它印出 `ready:` 開頭的那一行，讓它保持執行，下面的步驟在另一個終端機、同一個資料夾裡做。沒有 NVIDIA 顯示卡的話，看下方「不用 vLLM」和「llama.cpp、Ollama、LM Studio 和 MLX」兩節。

### 2. 從文件讀出欄位

```python
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")   # 剛才下載的資料夾；模型本身在 vLLM 服務裡跑

invoice = """Invoice INV-1042 from Acme Trading Ltd.
Invoice date: 2026-04-17
Total due: NT$3,480"""

result = extractor.extract(
    state=invoice,                       # 文件的文字
    fields={                             # 要從文件讀出哪些欄位
        "invoice_number": {"type": "text"},
        "invoice_date": {"type": "date"},
        "total_due": {"type": "number"},
        "due_date": {"type": "date", "instructions": "Payment due date"},
    },
)
print(result["answers"])
print(result["null_reasons"])
```

```text
{'invoice_number': 'INV-1042', 'invoice_date': '2026-04-17', 'total_due': 3480, 'due_date': None}
{'due_date': 'not_stated'}
```

這張發票沒寫付款期限，所以 `due_date` 是 None，`null_reasons` 寫出原因：`not_stated`（文件沒寫）。金額 `NT$3,480` 轉成了數字 3480。結果裡還有 `spans`（每個值在文字裡的位置）和 `confidence`，每個 key 的說明見 [docs/api.md](docs/api.md#response)（英文）。

### 3. 用 HTTP 送同一個請求

port 8000 的 fdem 服務收同樣的文件和欄位，格式是 JSON：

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

`spans` 是在 `state` 裡的字元位置：第 8 到 16 個字元就是 `INV-1042`。圖片放在 `image`（base64），PDF 頁面放在 `pdf` 並用 `page` 指定頁碼，細節見 [docs/api.md](docs/api.md)。

### 4. 描述欄位

每個欄位有一個英文名稱和一個 `type`。`instructions` 可以不填，用來告訴模型這個欄位是什麼意思。一次最多 20 個欄位。

| `type` | 回傳的值 | 例子 |
|---|---|---|
| `text` | 照文件寫法的文字 | `{"type": "text", "instructions": "Supplier company name"}` |
| `number` | 數字（`NT$3,480` 變成 3480） | `{"type": "number", "decimals": 2}` |
| `date` | `YYYY-MM-DD`，或照你給的 `format` | `{"type": "date", "format": "%d/%m/%Y"}` |
| `time` | `HH:MM`，24 小時制 | `{"type": "time"}` |
| `datetime` | `YYYY-MM-DDTHH:MM` | `{"type": "datetime"}` |
| `duration` | 以 `unit` 為單位的數字（seconds、minutes、hours、days、weeks、months 或 years） | `{"type": "duration", "unit": "hours"}` |
| `list` | `items` 組成的清單（沒指定就是文字） | `{"type": "list", "items": "date"}` |

表格就是 `items` 為欄位的清單：

```python
"line_items": {"type": "list", "instructions": "Invoice line items",
               "items": {"description": {"type": "text"}, "amount": {"type": "number"}}}
```

### 5. 同一份欄位清單跑很多文件

`extract_many` 用同一份欄位清單處理很多文件，例如同一種發票格式、一整個資料夾的發票：

```python
fields = {"invoice_number": {"type": "text"}, "total_due": {"type": "number"}}
invoices = [
    "Invoice INV-1042 from Acme Trading Ltd. Total due: NT$3,480",
    "Invoice INV-1043 from Blue Harbor Co. Amount payable: NT$12,600",
    "Receipt from Corner Cafe, paid in cash: NT$180",
]
# 換成資料夾裡的文字檔也一樣（要先 from pathlib import Path）：
# invoices = [path.read_text() for path in sorted(Path("invoices").glob("*.txt"))]

for result in extractor.extract_many(fields, invoices):
    if isinstance(result, Exception):    # 一份文件失敗不會中斷整批
        print("failed:", result)
    else:
        print(result["answers"])
```

```text
{'invoice_number': 'INV-1042', 'total_due': 3480}
{'invoice_number': 'INV-1043', 'total_due': 12600}
{'invoice_number': None, 'total_due': 180}
```

結果照輸入順序回來。收據沒有發票號碼，所以那一欄是 None。最多 32 份文件同時跑（`max_workers`）。每份文件的 prompt 開頭都一樣（fdem 的指示；fdem-4b 還包括你的欄位清單），所以 fdem 先把這段開頭送一次，vLLM 伺服器之後每份文件都直接重用。在一張 RTX 5090 上用 fdem-4b，`extract_many` 每秒從 20 張收據變 27 張。下圖比較的是 vLLM 伺服器本身開和不開 cache 的速度，包括 fdem 和 NuExtract3。原理見 [docs/api.md](docs/api.md#faster-repeated-requests)，完整數字見 [docs/results.md](docs/results.md#one-field-list-over-many-documents)（英文）。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/cache-speed-dark.svg">
  <img alt="同一份欄位清單、30 張收據文字、一張 RTX 5090 上每秒處理的文件數：fdem-9b 不開 cache 6.7、開 cache 12.3；fdem-4b 21.7 和 32.3；NuExtract3 27.2 和 31.5" src="docs/images/cache-speed-light.svg" width="720">
</picture>

### 6. 圖片和 PDF 頁面

```python
from pathlib import Path

fields = {"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}}
photo = extractor.extract(fields=fields, image=Path("receipt.jpg").read_bytes())      # PNG、JPEG 或 WebP
page = extractor.extract(fields=fields, pdf=Path("invoice.pdf").read_bytes(), page=1)  # 一次一頁
print(photo["answers"], page["answers"])
```

`receipt.jpg` 和 `invoice.pdf` 請換成你自己的檔案。PDF 頁面會同時讀它的文字層和轉成圖片的頁面。PDF 需要 Poppler（`apt install poppler-utils` 或 `brew install poppler`）。沒有文字的圖片無法拿文件文字核對答案，`checked` 會是 `unchecked`。

### 7. 從 Pydantic model 產生欄位

```python
from datetime import date
from pydantic import BaseModel, Field
from fdem import fields_from_pydantic

class Invoice(BaseModel):
    invoice_number: str
    invoice_date: date
    total_due: float = Field(description="Total amount due")

fields = fields_from_pydantic(Invoice)
print(fields)
```

```text
{'invoice_number': {'type': 'text', 'instructions': ''}, 'invoice_date': {'type': 'date', 'instructions': ''}, 'total_due': {'type': 'number', 'instructions': 'Total amount due'}}
```

`fields_from_json_schema` 對 JSON Schema 做一樣的事。更多例子（中文文件、表格、收據、PDF 頁面）見 [docs/cookbook.md](docs/cookbook.md)（英文）。

### 不用 vLLM

先下載模型（`hf download davidleitw/fdem-4b --local-dir fdem-4b`），`pip install ".[torch]"` 之後，把 `Extractor.vllm(...)` 換成 `Extractor.transformers("fdem-4b")`；要用 HTTP 就跑 `fdem-serve --model fdem-4b --backend transformers`。模型就在 Python 裡面跑，一次處理一個請求：fdem-4b 在 RTX 5090 上處理一張 benchmark 頁面圖，中位數約 5 秒。

### llama.cpp、Ollama、LM Studio 和 MLX

這些執行環境跑的是 GGUF 和 MLX 版本。用法是讓 fdem 在前面當 client（`--backend chat`）：fdem 組出訓練時的 prompt，送到執行環境相容 OpenAI 的 `/v1/chat/completions`，再檢查、轉換答案。

```bash
# 只下載 tokenizer 和 fdem.json，fdem 組 prompt 要用
hf download davidleitw/fdem-4b --exclude "*.safetensors" --local-dir fdem-4b

# llama.cpp
hf download davidleitw/fdem-4b-GGUF --local-dir fdem-4b-gguf
llama-server -m fdem-4b-gguf/fdem-4b-Q4_K_M.gguf --mmproj fdem-4b-gguf/mmproj-fdem-4b-bf16.gguf -c 16384 --jinja --port 8080
fdem-serve --model fdem-4b --backend chat --server-kind llama-server --server-url http://127.0.0.1:8080/v1

# Ollama（Modelfile 在 GGUF repo 和 examples/ollama/ 裡）
ollama create fdem-4b -f fdem-4b-gguf/Modelfile.fdem-4b
fdem-serve --model fdem-4b --backend chat --server-kind ollama --server-url http://127.0.0.1:11434/v1 --server-model fdem-4b

# Mac：mlx-vlm 0.7.9
python -m mlx_vlm.server --model davidleitw/fdem-4b-MLX-4bit --port 8080
fdem-serve --model fdem-4b --backend chat --server-kind mlx_vlm --server-url http://127.0.0.1:8080/v1

# LM Studio：載入 GGUF 和視覺部分的檔案，啟動本機服務，然後
fdem-serve --model fdem-4b --backend chat --server-kind lm-studio --server-url http://127.0.0.1:1234/v1
```

每個 `fdem-serve` 都會在 port 8000 起 fdem 服務。執行環境列出不只一個模型時，用 `--server-model` 指定。Python 的寫法：`Extractor.chat("fdem-4b", server_url="http://127.0.0.1:8080/v1", server_kind="llama-server")`。

公布的成績只在這種用法下成立，也就是由 fdem 當 client。直接拿自己的 prompt 呼叫 Ollama 或 llama.cpp，就跳過了訓練時的 prompt 和答案檢查，那樣的結果沒有量過。confidence 要靠執行環境回傳每個 token 的機率；沒有回傳時（例如 LM Studio），所有 `confidence` 都是 null，這時設了 `min_confidence` 門檻，所有填了值的欄位都會被擋掉。各環境的細節見 [docs/cookbook.md](docs/cookbook.md#local-runtimes-through-the-generic-backend) 和 [docs/api.md](docs/api.md#openai-compatible-chat-servers)。

## 模型與版本

兩個模型都看得懂文字和頁面圖片。欄位名稱必須是英文，文件和答案可以是任何語言。

| Repo | Base model | 格式 | 執行環境 | Weights | 成績 |
|---|---|---|---|---|---|
| [fdem-9b](https://huggingface.co/davidleitw/fdem-9b) | Qwen3.5-9B | bf16 safetensors | vLLM 0.33.0、Transformers | 19.3 GB | [見下方](#成績) |
| [fdem-4b](https://huggingface.co/davidleitw/fdem-4b) | Qwen3.5-4B | bf16 safetensors | vLLM 0.33.0、Transformers | 9.3 GB | [見下方](#成績) |
| [fdem-9b-FP8](https://huggingface.co/davidleitw/fdem-9b-FP8)、[fdem-4b-FP8](https://huggingface.co/davidleitw/fdem-4b-FP8) | 同上 | FP8（llm-compressor FP8_DYNAMIC） | vLLM 0.33.0 | 待測 | 待測 |
| [fdem-9b-GGUF](https://huggingface.co/davidleitw/fdem-9b-GGUF)、[fdem-4b-GGUF](https://huggingface.co/davidleitw/fdem-4b-GGUF) | 同上 | GGUF Q8_0 和 Q4_K_M，視覺部分 BF16 | llama.cpp、Ollama、LM Studio | 待測 | 待測 |
| [fdem-9b-MLX-4bit](https://huggingface.co/davidleitw/fdem-9b-MLX-4bit)、[fdem-4b-MLX-4bit](https://huggingface.co/davidleitw/fdem-4b-MLX-4bit)、[fdem-4b-MLX-8bit](https://huggingface.co/davidleitw/fdem-4b-MLX-8bit) | 同上 | MLX 4-bit 和 8-bit | Apple Silicon 上的 mlx-vlm | 待測 | 待測 |

<!-- pending: release run -->

預設選 fdem-9b。放不下 9B、處理日文，或需要速度時選 fdem-4b：短文件共用同一份欄位清單時，它每秒讀的文件是 fdem-9b 的 2.6 到 3.1 倍（只算開了 prompt cache 的 vLLM 伺服器本身、一張 RTX 5090：英文收據每秒 32 對 12 張，日文收據 40 對 13 張）。FP8 在 Ada、Hopper、Blackwell 顯示卡上用 FP8 運算；在 A100 上 vLLM 只把 weights 存成 FP8，運算還是 16-bit。每個版本都有自己量出來的成績，列在 [docs/results.md](docs/results.md#compressed-variants)，不要直接套用 bf16 的成績。

## 成績

每個模型考的是同一批文件，跟標準答案不一致的答案都經過人工判定，判定的人不知道答案是哪個模型寫的。「答對、答錯、留空」算的是文件有寫的欄位；「沒寫卻填了」算的是文件沒寫、模型卻填了值的欄位；最後一欄是（答錯＋沒寫卻填了）每 100 個欄位的數量。完整成績表、中文和日文、每個模型怎麼跑的：[docs/results.md](docs/results.md)（英文）。

**英文，保留的那一半**（343 份文件；有寫的欄位 2,957 個，沒寫的 218 個）。節錄：

<!-- from: .venv/bin/python benchmark/score.py (section "English"; rows selected and regrouped; last column derived) -->
| 模型 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 全對的文件 | 每 100 欄的答錯＋亂填 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 2,901 | 18 | 38 | 8 / 218 | 303 / 343 | **0.82** |
| **fdem-4b** | 2,896 | 31 | 30 | 6 / 218 | 296 / 343 | **1.17** |
| nuextract3 | 2,897 | 30 | 30 | 19 / 218 | 281 / 343 | 1.54 |
| qwen3.5-9b（base model） | 2,915 | 20 | 22 | 33 / 218 | 285 / 343 | 1.67 |
| qwen3.5-4b（base model） | 2,892 | 48 | 17 | 39 / 218 | 269 / 343 | 2.74 |
| llm-jp-4.1-8b | 2,702 | 131 | 124 | 37 / 218 | 214 / 343 | 5.29 |
| claude-sonnet | 2,894 | 10 | 53 | 0 / 218 | 302 / 343 | 0.31 |
| claude-haiku | 2,891 | 22 | 44 | 2 / 218 | 295 / 343 | 0.76 |
| gpt-6-luna | 2,876 | 42 | 39 | 12 / 218 | 275 / 343 | 1.70 |
| gemma-4-31b（給文字） | 2,825 | 64 | 68 | 8 / 218 | 266 / 343 | 2.27 |

**真實使用情境集**（198 份文件；有寫的欄位 1,765 個，沒寫的 390 個）：

<!-- from: .venv/bin/python benchmark/score.py --data benchmark/data/real-usage.jsonl (rows regrouped; last column derived) -->
| 模型 | 答對 | 答錯 | 留空 | 沒寫卻填了 | 全對的文件 | 每 100 欄的答錯＋亂填 |
|---|---|---|---|---|---|---|
| **fdem-9b** | 1,608 | 116 | 41 | 21 / 390 | 100 / 198 | **6.36** |
| **fdem-4b** | 1,578 | 126 | 61 | 20 / 390 | 86 / 198 | **6.77** |
| qwen3.5-9b（base model） | 1,636 | 105 | 24 | 67 / 390 | 93 / 198 | 7.98 |
| nuextract3 | 1,583 | 160 | 22 | 77 / 390 | 68 / 198 | 11.00 |
| qwen3.5-4b（base model） | 1,577 | 152 | 36 | 92 / 390 | 66 / 198 | 11.32 |
| clairic-flash（198 份中的 142 份） | 882 | 79 | 47 | 25 / 203 | 60 / 142 | 8.59 |

clairic-flash 是 Cloudflare 的線上擷取模型，目前只答了 198 份裡的 142 份，它那一列只算這些文件。它的欄位格式表達不了某些欄位（幣別、文件類型、品項表格等），所以有 133 份文件沒問它這些欄位，也不計入它的成績，不能直接跟其他列比。

速度（含硬體和執行環境）：<!-- pending: release run --> 待測（在一張 GPU 上用 vLLM 0.33.0 量，見 [docs/results.md](docs/results.md#speed)）。同一份欄位清單跑大量文件、開和不開 prompt cache 的比較：[docs/results.md](docs/results.md#one-field-list-over-many-documents)。

## Benchmark

[benchmark/](benchmark/README.md) 裡有兩份考卷、每個模型的答案、判定結果和計分程式，上面每個數字都能在沒有 GPU 的電腦上重算：

```bash
python benchmark/score.py                                        # 保留的那一半，15 個模型
python benchmark/score.py --data benchmark/data/real-usage.jsonl # 真實使用情境集，6 個模型
```

- **保留的那一半**：933 份文件（英文 343 份；繁體中文 DRCD 文章 270 篇；日文 JaWildText 收據 320 張），其中 313 份是頁面圖片，15 個模型。
- **真實使用情境集**：198 份文件（英文 140 份、中文 58 份），涵蓋商業、法律、政府和網頁文字，其中 25 份是頁面圖片，6 個模型。考卷定稿後修正了 32 個標準答案，改到的格子都重新盲審過。

沒有任何模型拿這些文件訓練過。頁面圖片放在 GitHub release 的 zip 裡，不在 git 裡。來源、授權和計分規則：[benchmark/README.md](benchmark/README.md)（英文）。

## 限制

- 一次一頁。多頁 PDF 要用 `page` 一頁一頁讀，合併各頁要自己處理。
- 每個請求最多 20 個欄位、200,000 個字元、16,384 個 token（prompt 加答案）。欄位名稱必須是英文。
- 只有圖片、沒有文字時，值沒辦法跟文件比對（`checked` 是 `unchecked`）。我們查過的圖片錯誤，多半是讀錯字：名字或代碼裡錯一個字或少一個字。
- 長的文字值（一段條款、附註記的地址）有時會被截短。需要數數的欄位（品項數、字數）常留空。
- `confidence` 來自模型的 token 機率，拿來排序哪些答案要人工看，不是答對的機率。
- 量過的語言是英文、繁體中文（文章閱讀題）和日文（收據，文字輸入）。其他語言沒測過。
- 成績只在 fdem 組 prompt 時成立。用別的 prompt 呼叫 weights（直接呼叫，或透過 Ollama、llama.cpp）沒有量過。

## 文件（英文）

- [docs/api.md](docs/api.md)：所有請求和回應的欄位、圖片和 PDF、Python 函式庫、各種 backend、prompt cache。HTTP API 的描述在 [docs/openapi.yaml](docs/openapi.yaml)。
- [docs/cookbook.md](docs/cookbook.md)：附指令和輸出的簡短範例。
- [docs/results.md](docs/results.md)：所有 benchmark 成績表、各版本、速度，以及怎麼重現。
- [benchmark/README.md](benchmark/README.md)：benchmark 的資料、計分方式、怎麼考自己的模型。
- [docs/roadmap.md](docs/roadmap.md)：v0.1.0 包含什麼、沒包含什麼。
- [CHANGELOG.md](CHANGELOG.md)。

## 開發

```bash
pip install -e . pytest
python -m pytest            # 不需要 GPU 或 model weights
```

問題和錯誤回報請開 [issue](https://github.com/davidleitw/fdem/issues)。要求移除 benchmark 裡的某份文件，也請開 issue。

## 授權

程式碼和模型 weights 都採用 Apache-2.0（[LICENSE](LICENSE)），和 Qwen3.5 base model 相同。Benchmark 的文件沿用各自來源的授權，列在 [benchmark/README.md](benchmark/README.md#sources-and-licences)。

## 引用

```bibtex
@software{lei2026fdem,
  author  = {Lei, David},
  title   = {{FDEM}: Field-level Data Extraction Model},
  version = {0.1.0},
  year    = {2026},
  url     = {https://github.com/davidleitw/fdem}
}
```

GitHub 也會讀 [CITATION.cff](CITATION.cff)。
