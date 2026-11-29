[English](api.md) | **中文**

# <a id="the-api-and-the-python-library"></a>API 與 Python 函式庫

照[快速開始](../README.zh-TW.md#快速開始)啟動模型。`examples/serve_vllm.sh` 會跑兩個程式：port 8091 的 vLLM 負責跑模型；port 8000 的 fdem API 負責組 prompt，再檢查、轉換答案。兩者都只聽 127.0.0.1。要從別台電腦連到 API，請設定 `API_HOST=0.0.0.0`，並在前面加上你自己的存取控管。

## <a id="request"></a>請求

`POST /v1/extract` 收這些 key：

- `fields`（必填）：最多 20 個欄位，每個是 `{"type", "instructions"?, "items"?, "format"?, "decimals"?, "unit"?, "min_confidence"?}`。
  - `type`：`text`、`number`、`date`、`time`、`datetime`、`duration` 或 `list`。
  - `instructions`：給模型看的說明。
  - `items`：清單的項目型別，或表格的各欄。
  - `format`：日期或時間的寫法，例如 `%d/%m/%Y`。
  - `decimals`：數字保留幾位小數。
  - `unit`：`duration` 的單位（`duration` 必填）。
  - `min_confidence`：這個欄位自己的門檻，會蓋過最外層的設定。
- 文件，用下面其中一種形式：
  - `state`：文字。
  - `image`：base64 的 PNG、JPEG 或 WebP。可以同時在 `state` 附上文字。
  - `pdf`：base64 的 PDF，搭配 `page`（從 1 開始，預設 1）和 `mode`：`text` 用 PDF 的文字層，`image` 用轉成圖片的頁面，`image_text`（預設）兩者都用。PDF 輸入需要 Poppler（`apt install poppler-utils`、`brew install poppler`），支援 Linux 和 macOS，不支援 Windows。
- `reference_date`（選填）：文件的日期，用來推算 "tomorrow"、"5 Aug" 這類寫法。
- `min_confidence`（選填）：confidence 低於它的欄位回傳 null。

上限：20 個欄位、200,000 個字元的文字、每張圖片或每個 PDF 24 MiB、每個請求 16,384 個 token（prompt 加答案）。透過 HTTP 送、沒有圖片或 PDF 的請求，JSON 本體另有 200,000 bytes 的上限，所以中文或日文以 UTF-8 送出時，大約 66,000 個字就會碰到（client 把非 ASCII 字元寫成 `\uXXXX` 跳脫字元的話更少）。欄位名稱必須是英文，文件和答案可以是任何語言。

## <a id="response"></a>回應

| Key | 內容 |
|---|---|
| `answers` | 每個欄位的值，已照型別轉換、統一格式。沒有可用的值時是 null。 |
| `null_reasons` | 每個 null 的原因：`not_stated`、`items_removed`（清單的每個項目都被拿掉了），或記在 `unresolved`、`dropped` 裡的原因。 |
| `confidence` | 0 到 1，取自模型自己的 token 機率。用來排序答案；它不是答對的機率。 |
| `spans` | 每個值出現的位置，是在 `state` 裡的字元位置（PDF 的話，是回應放在 `state` 裡的頁面文字）。 |
| `unresolved` | 找到了東西但無法確定，例如互相衝突的值、像 05/03/2026 這種日期，或沒寫 am/pm 的時間。 |
| `inferred` | 留在 `answers` 裡、但靠推測得到的值，例如 am/pm，或從 `reference_date` 取的年份。 |
| `dropped` | 模型給了、但被拿掉的值，例如因為文字裡找不到。 |
| `checked` | 值有跟文件文字比對過是 `text`；輸入是沒附文字的圖片時是 `unchecked`。 |
| `model`, `usage` | 模型名稱和 prompt 版本；token 數（prompt、從 cache 重用的、輸出）。 |

`GET /v1/health` 回報模型伺服器是否就緒，以及用的是哪個 prompt 版本。兩個 endpoint 的上限和錯誤碼都寫在 [openapi.yaml](openapi.yaml) 和 [fdem/serve.py](../fdem/serve.py) 的 docstring 裡。

## <a id="python-library"></a>Python 函式庫

```python
from pathlib import Path
from fdem import Extractor

extractor = Extractor.vllm("fdem-9b")          # the vLLM server from serve_vllm.sh (default http://127.0.0.1:8091)
result = extractor.extract(
    fields={"seller": {"type": "text"}, "total": {"type": "number"}, "date": {"type": "date"}},
    image=Path("receipt.jpg").read_bytes(),
)
print(result["answers"], result["null_reasons"])
```

結果的 key 跟 HTTP 回應一樣。不用 vLLM 的話，transformers backend（`pip install ".[torch]"`）也能用發布的模型資料夾讀圖片和 PDF 頁面，一次處理一個請求。

`extract()` 出錯時丟出 `fdem.ExtractionError`：它的 `status` 是 HTTP 狀態碼，`code`、`message`、`extra` 對應 HTTP 錯誤回應的內容。建構函式在這些情況丟出例外：prompt 版本不認得，或 `fdem.json` 不存在、格式錯誤時丟 `ValueError`；缺 tokenizer 檔案時丟 `OSError`；連不到模型伺服器，或自動尋找模型時沒有剛好找到一個可用的模型，丟 `fdem.extract.ModelServerError`（一種 `RuntimeError`）。

### <a id="openai-compatible-chat-servers"></a>OpenAI 相容的 chat 伺服器

`Extractor.chat()` 搭配本機的 tokenizer 資料夾，可以接任何相容 OpenAI 的 `/v1/chat/completions` 伺服器：

```python
extractor = Extractor.chat(
    "fdem-9b",
    server_url="http://127.0.0.1:8080/v1",
    model_id="the-id-from-/v1/models",
    server_kind="mlx_vlm",
)
```

這個 client 送出 fdem 的 system 和 user 訊息（文字和 data URL 圖片輸入都一樣），用 temperature 0、不串流，送出前先用本機 tokenizer 檢查組好的 prompt。支援 [llama-server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)、[Ollama 的 `/v1` 相容 API](https://docs.ollama.com/api/openai-compatibility)、[mlx-vlm 0.7.9](https://pypi.org/project/mlx-vlm/0.7.9/) 和 [LM Studio](https://lmstudio.ai/docs/developer/openai-compat/chat-completions)。通用的 `chat` 類型和 `llama-server` 會送 `chat_template_kwargs.enable_thinking=false`，這是 vLLM 和 llama.cpp 的寫法；Ollama 用 `reasoning_effort="none"`，mlx-vlm 用 `enable_thinking=false`。LM Studio 文件裡的 chat 請求格式沒有逐次關閉思考模式的開關，所以在 LM Studio 上請用不會思考的模型或 chat template。

只有回應裡有 OpenAI 格式、逐 token 的 `logprobs.content`，而且跟本機 tokenizer 對得上時，才讀得到 confidence。Ollama 目前的 OpenAI 相容 endpoint 接受這個參數，也可能回傳這些 logprobs；LM Studio 文件裡的 chat endpoint 沒有提供。沒有 logprobs 或對不上時，`Extractor.chat()` 仍會在 `confidence` 列出每個要求的欄位，值是 `null`。這時設了 `min_confidence`，confidence 是 null 的已填值一樣會被擋掉。

### <a id="batch-extraction"></a>批次擷取

```python
results = extractor.extract_many(
    {"seller": {"type": "text"}},
    ["Seller: Acme.", {"image": Path("receipt.jpg").read_bytes()}],
    max_workers=4,
)
for result in results:
    if isinstance(result, Exception):
        print(result)
    else:
        print(result["answers"])
```

每份文件是一段文字，或是傳給 `extract()` 的參數 mapping，例如 `image`、`pdf`、`page` 或 `reference_date`。文件要用 list 或其他可迭代物件傳入；單獨一個字串、bytes 或 mapping 會丟出 `TypeError`。整批共用一份欄位清單，照輸入順序回傳一般的回應，或該份文件的例外。用 vLLM 時，最多同時跑 `max_workers` 份（預設 32，也就是 serve_vllm.sh 的 `--max-num-seqs`），第一個文字請求會先預熱 cache（先單獨送出共用的 prompt 開頭，見[重複請求更快](#faster-repeated-requests)）。chat backend 先單獨跑第一份文件，之後最多同時跑 `max_workers` 份（預設 8）。Transformers 一份一份跑。如果 chat 執行環境一次只處理一個請求，其他請求會在它的佇列裡等，而每個請求都要在 fdem 的 300 秒逾時內完成，所以硬體比較慢時請調低 `max_workers`。

HTTP API 每個請求收一份文件。要處理一批，就同時送出多個 `fields` 相同的 `POST /v1/extract` 請求，vLLM 和 chat backend 會平行處理。用 vLLM 時，API 第一次看到某份欄位清單就會先預熱 cache，所以同時送出、`fields` 相同的請求都會重用共用的開頭。Transformers 一次處理一個。每個請求各自成功或失敗，只要重試失敗的那些。

### <a id="fields-from-a-schema"></a>從 schema 產生欄位

```python
from fdem import fields_from_json_schema

fields = fields_from_json_schema({
    "type": "object",
    "properties": {
        "invoice_date": {"type": "string", "format": "date", "description": "Date issued"},
        "total_due": {"type": "number", "description": "Total amount due"},
    },
})
```

Pydantic v2 的 model class 用 `fields_from_pydantic(Invoice)`。Pydantic 不是必裝的套件。description 會變成欄位的 instructions。這兩個函式接受字串（包括 `date`、`time`、`date-time` 和 `duration` 格式）、數字、整數、這些型別組成的陣列，以及由這些純量型別組成的扁平物件陣列。數字和整數都用 fdem 的 `number` 型別。duration 欄位預設以秒為單位，日曆上的期間請把 `unit` 設成 `months` 或 `years`。`Optional[X]`、`X | None` 這類可以是空值的欄位，轉換方式跟 `X` 一樣。布林、enum、其他 union 和巢狀物件會丟出 `ValueError`，並指出是哪個屬性。產生的欄位沿用 fdem 的輸出規則，包括缺少的值回傳 null。

## <a id="examples"></a>範例

[examples/](../examples/) 裡有：

- `invoice.json`：含表格列的請求。
- `notice.json`：一則中文公告。晚上8點回傳 `20:00`；2小時回傳 `2`，因為請求要的單位是小時。
- `api_request.sh`：把其中一個檔案送到執行中的 API：`./examples/api_request.sh examples/notice.json`。
- [`extract.mjs`](../examples/extract.mjs)：只用 Node.js 18+ 和 `fetch`，送出範例發票文字和一張 base64 頁面圖片。用一張 PNG、JPEG 或 WebP 的發票頁面執行 `node examples/extract.mjs invoice.png`。兩個 HTTP 範例都會讀 `API_URL`（有設定的話）。
- `library_example.py`：Python 函式庫的用法。

## <a id="faster-repeated-requests"></a>重複請求更快

欄位清單相同的請求，prompt 的開頭都一樣：fdem 的指示加上欄位清單（fdem-9b 只有指示，因為它的文件放在欄位前面）。vLLM 可以把這段開頭算好留著，之後的請求就跳過不再算。每個回應的 `usage.cached_tokens` 會顯示重用了多少個 prompt token。

以 Qwen3.5 為 base model 的模型，要做到這件事需要三樣東西，`examples/serve_vllm.sh` 和函式庫三樣都做了：

1. `--enable-prefix-caching`：留住最近算過的 prompt 開頭。
2. `--prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint`。Qwen3.5 有些層是循環式的：這些層只保留一個隨著讀入持續更新的狀態，不像一般的層每個 token 各存一筆，而 vLLM 只能從存下這個狀態的位置開始重用。它預設每 576 個 token 存一次，比短欄位清單的共用開頭還長。這兩個參數讓它能在共用開頭的結尾存下狀態，以 64 個 token 為單位。
3. 預熱請求。`Extractor` 第一次看到某份欄位清單時，會在真正的請求之前先單獨送出共用的開頭（只輸出 1 個 token）。之後用這份欄位清單的請求，就從存下的狀態接著算。`extract()`、`extract_many()` 和 HTTP API 都會這樣做。頁面圖片和 PDF 頁面不預熱：圖片占了它們 prompt 的大部分。

![英文收據以文字送入，prompt token 數的中位數：fdem-4b 共用的開頭是 749 個 token 中的 449 個，結束在 576 之前（只開 prefix caching 時，vLLM 每 576 個 token 存一次狀態），所以什麼都沒重用；fdem-9b 是 1,515 個中的 1,025 個，超過 576，所以只開 prefix caching 會重用 576 個 token。開兩個參數並先送一次預熱請求，狀態就存在每段共用開頭的結尾。](images/cache-resume-zh.svg)

30 張收據文字、同一份欄位清單、一張 RTX 5090、同時 32 個請求、開 MTP 推測解碼，只算 vLLM 伺服器本身，每秒處理的文件數 fdem-4b 從 21.7 變 32.3，fdem-9b 從 6.7 變 12.3。每一批文件、每個模型，以及同樣設定下的 NuExtract3：[results.zh-TW.md](results.zh-TW.md#one-field-list-over-many-documents)。

請求同時進行時才有加速，例如 `extract_many` 或同時送出的 HTTP 請求。透過 `extract_many`，預熱讓 fdem-4b 在英文收據上每秒從 20.4 份變 27.5 份。一次只送一個請求時不會變快：預熱後 fdem-4b 反而慢了約 15%。

如果用自己的指令啟動 vLLM，請加上第 1、2 步的參數（以及會填入 `usage.cached_tokens` 的 `--enable-prompt-tokens-details`）。沒加的話，預熱請求還是會送出（每份欄位清單一次），但短的欄位清單什麼都重用不到。如果永遠一次只送一個請求，就不要加這些參數。

fdem-9b 還能重用文件：同一份文件分成幾個請求、各問不同的欄位清單，後面的請求大部分都不用重算。

## GPU

公布的 vLLM 數字都是在一張 RTX 5090（32 GB）、vLLM 0.33.0 上量的。vLLM 需要的顯示卡記憶體比 weights 多：它還要放每個請求的內容（prompt 加答案，最多 16,384 個 token）和 cache。光是 weights 就要：

| 模型 | Weights | 執行環境 |
|---|---|---|
| fdem-9b | 19.3 GB | vLLM |
| fdem-9b-FP8 | 14.0 GB | vLLM |
| fdem-4b | 9.3 GB | vLLM |
| fdem-4b-FP8 | 6.8 GB | vLLM |
| fdem-9b-GGUF | Q8_0 9.5 GB 或 Q4_K_M 5.6 GB，讀頁面圖片另加視覺部分的檔案（0.92 GB） | llama.cpp、Ollama、LM Studio |
| fdem-4b-GGUF | Q8_0 4.5 GB 或 Q4_K_M 2.7 GB，讀頁面圖片另加視覺部分的檔案（0.68 GB） | llama.cpp、Ollama、LM Studio |

Apple Silicon 的 Mac 請用 MLX 版本搭配 mlx-vlm（[使用範例](cookbook.zh-TW.md#mac-with-mlx)）。GGUF 檔怎麼跑：[使用範例](cookbook.zh-TW.md#local-runtimes-through-the-generic-backend)；它們在 RTX 5090 上用 llama-server 時最多用了多少顯示卡記憶體：[results.zh-TW.md](results.zh-TW.md#speed)。

要在比較小的顯示卡上用 vLLM，先從表裡選小一點的模型，再修改 `examples/serve_vllm.sh`：調低 `--max-num-seqs`（同時處理幾個請求，那裡設 32）；如果有其他程式也在用這張卡，再調低 `--gpu-memory-utilization`（vLLM 占用顯示卡的比例，那裡設 0.90）。`--max-model-len` 要維持 16384 以上，fdem 最長的請求需要這麼多。
