[English](cookbook.md) | **中文**

# <a id="cookbook"></a>使用範例

簡短的範例。每個都從 port 8000 上執行中的 fdem API 或 Python 函式庫開始，附上確切的指令，並列出輸出的格式。實際的值會隨模型和文件而不同，格式不會。回應的每個 key 都在 [api.zh-TW.md](api.zh-TW.md) 說明。

除非範例另有說明，都先用 vLLM 啟動 API（Linux、NVIDIA 顯示卡）：

```bash
pip install . vllm==0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM on :8091, the fdem API on :8000
# 讓它保持執行；印出 ready: 開頭的那一行之後，在另一個終端機跑下面的範例
```

## <a id="invoice-text-with-line-items"></a>有品項的發票文字

[examples/invoice.json](../examples/invoice.json) 要四個欄位，加上一個品項表格。

```bash
./examples/api_request.sh examples/invoice.json
```

預期的 `answers`：

```json
{"invoice_number": "INV-1042", "company": "Acme Trading Ltd.", "invoice_date": "2026-04-17", "total_due": 3480,
 "items": [{"description": "Blue notebooks", "amount": 1200}, {"description": "Thermal paper rolls", "amount": 2280}]}
```

回應裡還有 `null_reasons`、`confidence`、`spans`、`unresolved`、`inferred`、`dropped`、`checked`、`model` 和 `usage`。

## <a id="chinese-notice-with-a-time-and-a-duration"></a>有時間和時長的中文公告

[examples/notice.json](../examples/notice.json) 是一則中文公告。晚上8點變成 24 小時制的時間；2小時變成數字，因為欄位要的單位是小時。

```bash
./examples/api_request.sh examples/notice.json
```

預期的 `answers`：`{"work_date": "2026-11-12", "start_time": "20:00", "duration": 2}`。

## <a id="receipt-photo"></a>收據照片

只送圖片，fdem 會讀頁面。用函式庫（[examples/library_example.py](../examples/library_example.py)），搭配一個只有 `fields` 的 JSON 檔：

```bash
cat > receipt_fields.json <<'EOF'
{"fields": {"merchant": {"type": "text"}, "date": {"type": "date"}, "total": {"type": "number"},
            "currency": {"type": "text", "instructions": "ISO 4217 code"}}}
EOF
MODEL_DIR=fdem-9b python examples/library_example.py receipt_fields.json --image receipt.jpg
```

輸出格式：

```json
{"answers": {"merchant": "...", "date": "YYYY-MM-DD", "total": 12.5, "currency": null},
 "null_reasons": {"currency": "not_stated"},
 "confidence": {"merchant": 0.99, "date": 0.98, "total": 0.97, "currency": 0.95},
 "checked": {"merchant": "unchecked", "date": "unchecked", "total": "unchecked", "currency": "unchecked"}}
```

如果有這頁的 OCR 文字，就放在 `state` 跟圖片一起送，fdem 會拿那段文字核對值。只送圖片時，`checked` 是 `unchecked`，也沒有 `spans`。

## <a id="one-pdf-page"></a>PDF 的一頁

`pdf` 放 base64 的檔案，`page` 放從 1 開始的頁碼。`mode` 是 `text`（PDF 的文字層）、`image`（轉成圖片的頁面）或 `image_text`（兩者都用，預設值）。伺服器需要 Poppler（`apt install poppler-utils`）。

```bash
python3 - <<'EOF' > pdf_request.json
import base64, json
print(json.dumps({
    "pdf": base64.b64encode(open("statement.pdf", "rb").read()).decode(),
    "page": 2,
    "fields": {"account_number": {"type": "text"}, "closing_balance": {"type": "number"},
               "statement_date": {"type": "date"}},
}))
EOF
./examples/api_request.sh pdf_request.json
```

回應會在 `state` 裡附上它用的頁面文字，`spans` 是那段文字裡的位置。多頁文件請一個請求送一頁，再合併結果。

## <a id="many-documents-with-one-field-list"></a>同一份欄位清單跑很多文件

`extract_many` 用同一份欄位清單處理很多文件，照輸入順序回傳結果。失敗的文件會在它的位置回傳一個例外，不會中斷整批。

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")
fields = {"seller": {"type": "text"}, "total": {"type": "number"}}
documents = ["Seller: Acme. Total: 40 USD", {"image": Path("receipt.jpg").read_bytes()}]
for result in extractor.extract_many(fields, documents):
    print(result if isinstance(result, Exception) else result["answers"])
```

輸出格式：每份文件一個 `{"seller": ..., "total": ...}`。用 vLLM 時，fdem 只送一次 prompt 共用的開頭，每份文件都重用它：30 張收據文字，只算 vLLM 伺服器本身，每秒讀的文件數變成 1.5 倍（fdem-4b）和 1.8 倍（fdem-9b）（[原理](api.zh-TW.md#faster-repeated-requests)、[數字](results.zh-TW.md#one-field-list-over-many-documents)）。

## <a id="fields-from-a-json-schema-or-a-pydantic-model"></a>從 JSON Schema 或 Pydantic model 產生欄位

```python
from datetime import date
from pydantic import BaseModel
from fdem import fields_from_json_schema, fields_from_pydantic

fields = fields_from_json_schema({
    "type": "object",
    "properties": {
        "invoice_date": {"type": "string", "format": "date", "description": "Date issued"},
        "total_due": {"type": "number", "description": "Total amount due"},
    },
})
# {"invoice_date": {"type": "date", "instructions": "Date issued"},
#  "total_due": {"type": "number", "instructions": "Total amount due"}}

class Invoice(BaseModel):
    invoice_number: str
    invoice_date: date
    total_due: float

fields = fields_from_pydantic(Invoice)
# {"invoice_number": {"type": "text", "instructions": ""}, "invoice_date": {"type": "date", "instructions": ""},
#  "total_due": {"type": "number", "instructions": ""}}
```

扁平物件組成的陣列會變成表格。`Optional[X]`、`X | None` 這類可以是空值的欄位，轉換方式跟 `X` 一樣。布林、enum、其他 union 和巢狀物件會丟出 `ValueError`，並指出是哪個屬性。Pydantic 不是必裝的套件。

## <a id="http-and-the-openapi-description"></a>HTTP 和 OpenAPI 描述

[openapi.yaml](openapi.yaml) 描述 `POST /v1/extract` 和 `GET /v1/health`，包括上限和錯誤碼。把它載入任何 OpenAPI 工具，就能產生 client。

```bash
curl -s localhost:8000/v1/health
```

health 回應會說模型伺服器是否就緒，以及用的是哪個 prompt 版本。錯誤以 JSON 回傳，裡面有錯誤碼和訊息，例如欄位型別是 fdem 不認得的。

## Node.js

[examples/extract.mjs](../examples/extract.mjs) 只用 Node.js 18+ 和 `fetch`。它先送 `invoice.json` 裡的發票文字，再用同樣的欄位送一張頁面圖片。

```bash
node examples/extract.mjs invoice.png
```

它會印出兩行 `answers`，第一行就是「有品項的發票文字」那一節的結果。`API_URL` 可以換掉預設的 `http://127.0.0.1:8000`。

## <a id="local-runtimes-through-the-generic-backend"></a>透過通用 backend 接本機執行環境

llama.cpp、Ollama、LM Studio 和 mlx-vlm 透過相容 OpenAI 的 `/v1/chat/completions` endpoint 跑 GGUF 和 MLX 版本。fdem 的 chat backend（`--backend chat`）在前面當 client：它組出訓練時的 prompt，用本機 tokenizer 檢查長度，以 temperature 0、關閉思考模式送出，再檢查、轉換答案。公布的成績只在這種用法下成立。fdem 在本機需要模型的 tokenizer 和 `fdem.json`，從 bf16 的 repo 下載、不要 weights：

```bash
hf download davidleitw/fdem-4b --exclude "*.safetensors" --local-dir fdem-4b
```

`--server-kind` 告訴 fdem 它接的是哪個執行環境，才能送出那個環境關閉思考模式的開關：`llama-server`、`ollama`、`mlx_vlm`、`lm-studio`，其他相容 OpenAI 的伺服器用 `chat`。執行環境在 `/v1/models` 列出不只一個模型時，用 `--server-model` 指定要用的模型。

**llama.cpp**（`llama-server`，CPU 或 GPU）：

```bash
hf download davidleitw/fdem-4b-GGUF --local-dir fdem-4b-gguf
llama-server -m fdem-4b-gguf/fdem-4b-Q4_K_M.gguf --mmproj fdem-4b-gguf/mmproj-fdem-4b-bf16.gguf \
  -c 16384 --jinja --port 8080
# 伺服器準備好後，在另一個終端機：
fdem-serve --model fdem-4b --backend chat --server-kind llama-server --server-url http://127.0.0.1:8080/v1
```

8-bit 的檔案改用 `fdem-4b-Q8_0.gguf`；9B 的話，把所有 `4b` 換成 `9b`。

**Ollama**，用 Q4_K_M 的 Modelfile（在 GGUF repo 裡，也在 `examples/ollama/`，檔名是 `Modelfile.fdem-4b` 和 `Modelfile.fdem-9b`），Ollama app 或 `ollama serve` 要在執行中：

```bash
ollama create fdem-4b -f fdem-4b-gguf/Modelfile.fdem-4b
fdem-serve --model fdem-4b --backend chat --server-kind ollama --server-url http://127.0.0.1:11434/v1 --server-model fdem-4b
```

Ollama 也能讀頁面圖片：發布前的快速測試（Ollama 0.40.18、Q4_K_M、保留的那一半裡的 50 列）裡，兩個模型把 25 列頁面圖片都答了。答案跟 llama-server 一致的比例：[results.zh-TW.md](results.zh-TW.md#ollama)。

**LM Studio**：載入 GGUF 和它的視覺部分檔案，啟動本機伺服器（port 1234），然後：

```bash
fdem-serve --model fdem-4b --backend chat --server-kind lm-studio --server-url http://127.0.0.1:1234/v1
```

不管哪一種，fdem API 都在 port 8000，收的請求跟上面一樣。Python 的寫法：

```python
from fdem import Extractor

extractor = Extractor.chat("fdem-4b", server_url="http://127.0.0.1:8080/v1", server_kind="llama-server")
# Ollama: Extractor.chat("fdem-4b", server_url="http://127.0.0.1:11434/v1", model_id="fdem-4b", server_kind="ollama")
```

只有執行環境回傳每個 token 的對數機率、而且跟本機 tokenizer 對得上時，才讀得到 confidence。LM Studio 的 chat endpoint 不回傳；Ollama 的可能會。沒有的話每個欄位的 `confidence` 都是 null，這時設了 `min_confidence` 門檻，所有填了值的欄位都會被擋掉，所以在這類執行環境上不要設 `min_confidence`。細節：[api.zh-TW.md](api.zh-TW.md#openai-compatible-chat-servers)。

## <a id="mac-with-mlx"></a>Mac 上用 MLX

在 Apple Silicon 上，由 mlx-vlm 跑 MLX 版本（`fdem-4b-MLX-4bit`、`fdem-4b-MLX-8bit`、`fdem-9b-MLX-4bit`）。各版本量到的記憶體用量在 [results.zh-TW.md](results.zh-TW.md#speed)。

```bash
pip install mlx-vlm==0.7.9
hf download davidleitw/fdem-4b --exclude "*.safetensors" --local-dir fdem-4b
python -m mlx_vlm.server --model davidleitw/fdem-4b-MLX-4bit --port 8080
# 伺服器準備好後，在另一個終端機：
fdem-serve --model fdem-4b --backend chat --server-kind mlx_vlm --server-url http://127.0.0.1:8080/v1
```

`mlx_vlm.server` 的 `--enable-thinking` 不要打開。然後照上面的範例把請求送到 port 8000。MLX 版本有自己的成績，在 [results.zh-TW.md](results.zh-TW.md#compressed-variants)。
