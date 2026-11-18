<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png">
  <img alt="FDEM：讀文件、填有寫的欄位、說明沒寫的欄位" src="docs/images/banner-light.png">
</picture>

**FDEM**（Field-level Data Extraction Model，欄位資料擷取模型）從文件中擷取你指定的欄位。給它一份文件（文字、頁面圖片或 PDF 的某一頁）和欄位清單，它替每個欄位回一個值。文件沒寫的欄位回空值（null）並附上原因；沒把握時寧可留空，不亂猜。

Hugging Face 上的模型：[fdem-4b](https://huggingface.co/davidleitw/fdem-4b)、[fdem-9b](https://huggingface.co/davidleitw/fdem-9b)。Benchmark：[fdem-benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark)。[English](README.md)

https://github.com/user-attachments/assets/c5054a24-deb2-486d-99ec-03c9faa487e0

![一個請求在 fdem 裡的流程](docs/images/flow.svg)

## 為什麼用 fdem

以下是 benchmark 保留那一半裡的英文文件（343 份；文件有寫的欄位 2,957 個，沒寫的 218 個）：

- **文件沒寫的欄位，它會留空。** 文件沒寫的 218 個欄位，fdem-9b 和 fdem-4b 各只填了 5 個。9B 以下的開源模型填了 19 到 119 個；Claude Haiku 填了 2 個，GPT-6 Luna 填了 12 個。
- **9B 以下的開源模型裡，錯的和亂填的最少。** 每 100 個欄位裡，答錯加上文件沒寫卻填了的：fdem-9b 0.91 個、fdem-4b 1.17 個，接著是 NuExtract3 1.54 個。fdem-9b 也低於 Gemma 4 31B（2.27）和 GPT-6 Luna（1.70）；Claude Haiku 是 0.76。
- **每個答案都能查核。** 每個欄位都附上值在文字裡的位置、空值的原因和 confidence，可疑的答案可以交給人看。

![每 100 個欄位裡，錯的或亂填的有幾個](docs/images/results.svg)

沒有任何模型拿這些文件訓練過。每個模型考的是同一批文件，跟標準答案不一致的答案都經過人工判定，判定的人不知道答案是哪個模型寫的。完整成績表、中文和日文成績、已知限制：[docs/results.md](docs/results.md)（英文）。

## 模型

| 模型 | Base model | Weights | 什麼時候選它 |
|---|---|---|---|
| [fdem-9b](https://huggingface.co/davidleitw/fdem-9b) | Qwen3.5-9B | 19.3 GB | 預設用這個 |
| [fdem-4b](https://huggingface.co/davidleitw/fdem-4b) | Qwen3.5-4B | 9.3 GB | 顯示卡放不下 9B，或很多文件共用同一份欄位清單 |

兩個都看得懂文字和頁面圖片。欄位名稱必須是英文，文件和答案可以是任何語言。

## 快速開始

需要 Python 3.12，以及 Linux 上的 NVIDIA 顯示卡。公布的數字都在一張 RTX 5090（32 GB）上跑出來。

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install . vllm==0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM 在 :8091，fdem 服務在 :8000
```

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

這張發票沒寫付款期限，所以 `due_date` 是空值，原因是 `not_stated`（文件沒寫）。金額 `NT$3,480` 轉成了數字 3480。`spans` 是每個值在 `state` 裡的字元位置。

## 文件（英文）

- [docs/api.md](docs/api.md)：所有請求和回應的欄位、圖片和 PDF、Python 函式庫、範例、prompt cache。
- [docs/results.md](docs/results.md)：所有 benchmark 成績表、fdem-9b 和 fdem-4b 的比較、已知限制。
- [benchmark/README.md](benchmark/README.md)：benchmark 的資料、計分方式、如何重跑每個模型。
- [docs/roadmap.md](docs/roadmap.md)：考慮中的方向。

## 開發

```bash
pip install -e . pytest
python -m pytest            # 不需要 GPU 或 model weights
```

## 問題回報

請開 [issue](https://github.com/davidleitw/fdem/issues)。要求移除 benchmark 裡的某份文件，也請開 issue。

## 授權

程式碼和模型 weights 都採用 Apache-2.0（[LICENSE](LICENSE)），和 Qwen3.5 base model 相同。Benchmark 的文件沿用各自來源的授權，列在 [benchmark/README.md](benchmark/README.md#sources-and-licences)。
