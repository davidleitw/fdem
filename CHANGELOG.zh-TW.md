[English](CHANGELOG.md) | **中文**

# <a id="changelog"></a>更新紀錄

## <a id="010-unreleased"></a>0.1.0（尚未發布）
<!-- pending: release date -->

第一個公開版本。

### <a id="models"></a>模型

- **fdem-9b**：Qwen3.5-9B 的 fine-tune，prompt 是 `general-v7-en`（先文件、後欄位）。合併後的 bf16 weights，19.3 GB。
- **fdem-4b**：Qwen3.5-4B 的 fine-tune，prompt 是加上型別約定的 `general-v8-en`（先欄位、後文件）。合併後的 bf16 weights，9.3 GB。
- 每個模型資料夾都有 `fdem.json`，寫著它用的 prompt 版本，套件會讀這個檔。

### <a id="variants-each-with-its-own-measured-scores"></a>各個版本，各自量過成績

- 給 vLLM 用的 FP8 版本：`fdem-9b-FP8`、`fdem-4b-FP8`（llm-compressor FP8_DYNAMIC）。
- 給 llama.cpp 用的 GGUF Q8_0 和 Q4_K_M，視覺部分是 BF16：`fdem-9b-GGUF`、`fdem-4b-GGUF`。Ollama 的 Modelfile 在 `examples/ollama/`，跟 llama-server 對照做過快速測試。
- 給 Apple Silicon 用的 MLX，透過 mlx-vlm 跑：`fdem-9b-MLX-4bit`、`fdem-4b-MLX-4bit`、`fdem-4b-MLX-8bit`。

### <a id="package"></a>套件

- `Extractor` 有三種 backend：vLLM、Transformers（在同一個 Python 程序裡跑，一次一個請求），以及通用的 OpenAI 相容 chat backend，給 llama-server、Ollama、LM Studio 和 mlx-vlm 用。不論哪種 backend，都由 fdem 組出訓練時的 prompt 並檢查答案。
- `extract_many(fields, documents)`：用同一份欄位清單處理很多文件，結果照輸入順序回來，每份文件的錯誤各自回報；用 vLLM 時預設最多同時 32 份。
- vLLM 的 prompt cache 預熱：遇到新的欄位清單時，第一個文字請求會先單獨送出 prompt 共用的開頭（只輸出 1 個 token），之後用同一份欄位清單的請求就能重用它；`extract()`、`extract_many()` 和 HTTP API 都會這樣做。`examples/serve_vllm.sh` 加上了這需要的兩個 vLLM 參數（`--prefix-match-unit 64 --enable-mamba-shared-prefix-checkpoint`）。30 張收據文字、一張 RTX 5090、同時 32 個請求、開 MTP 推測解碼，只算 vLLM 伺服器本身，不開和開 cache：fdem-4b 每秒 21.7 → 32.3 份文件，fdem-9b 6.7 → 12.3 份。
- `fields_from_json_schema` 和 `fields_from_pydantic`：從 JSON Schema 或 Pydantic v2 model 產生欄位清單，可以是空值的欄位也支援。
- 公開 API 都有型別標註，並附 `py.typed` 標記。
- HTTP 服務 `fdem-serve`，提供 `POST /v1/extract` 和 `GET /v1/health`，描述在 `docs/openapi.yaml`。輸入可以是文字、一張頁面圖片，或 PDF 的一頁（文字層、轉成圖片的頁面，或兩者一起）。
- 每個空值附上原因；輸入是文字時，每個值附上它在文字裡的字元位置，執行環境有回傳 token 機率時還附上 confidence。

### Benchmark

- 保留的那一半：933 份文件（英文、繁體中文 DRCD、日文 JaWildText），其中 313 份是頁面圖片，附 15 個模型的答案。
- 真實使用情境集：198 份英文和中文的商業、法律、政府和網頁文件，其中 25 份是頁面圖片，附 6 個模型的答案；改了 39 個標準答案（6 個更正答案、33 個欄位不再計分），改到的格子都重新盲審過。
- 計分程式會讀 `skipped_fields`（沒問那個模型的欄位）；文件沒寫的欄位被填了值，如果判定是 `gold_questionable`，就算成沒填。
- 頁面圖片（622 張）以 `fdem-benchmark-images.zip` 放在 GitHub release，校驗碼在 `benchmark/images.sha256`。

### <a id="examples-and-docs"></a>範例和文件

- `examples/`：請求檔、shell client、Python 函式庫範例、用 Node.js `fetch` 的 client、啟動 vLLM 的腳本、Ollama 的 Modelfile。
- `docs/cookbook.md`、附各版本成績和速度的 `docs/results.md`、`benchmark/README.md`、`CITATION.cff`。
- `benchmark/speed/cache-20261128.json`：prompt cache 的量測資料（144 組：四個模型、四批文件、各種 cache 設定和送法）；`benchmark/speed/library-cache-20261128.json`（兩批收據文字透過 fdem 自己的 client 跑，fdem-4b 和 fdem-9b）；以及 `benchmark/speed/plot_cache.py`，它用 `cache-20261128.json` 畫出 README 裡的圖。
