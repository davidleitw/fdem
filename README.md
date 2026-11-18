<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png">
  <img alt="FDEM: read the page, fill what's there, say what isn't" src="docs/images/banner-light.png">
</picture>

**Field-level Data Extraction Model.** Give it a document (text, a page image or a PDF page) and a list of fields. It returns one value per field. When the document does not state a field, the value is null and the response says why. When unsure, it leaves a field empty rather than guess.

Models on Hugging Face: [fdem-4b](https://huggingface.co/davidleitw/fdem-4b), [fdem-9b](https://huggingface.co/davidleitw/fdem-9b). Benchmark: [fdem-benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark). [中文說明](README.zh-TW.md)

https://github.com/user-attachments/assets/c5054a24-deb2-486d-99ec-03c9faa487e0

![How a request flows through fdem](docs/images/flow.svg)

## Why fdem

On the English documents of the benchmark's held-back half (343 documents, 2,957 stated fields and 218 unstated):

- **It leaves unstated fields empty.** Of the 218 fields the documents do not state, fdem-9b and fdem-4b each fill 5. Open models of 9B parameters or less fill 19 to 119. Claude Haiku fills 2 and GPT-6 Luna 12.
- **Fewest wrong or invented values among open models of 9B or less.** Wrong answers plus values filled for unstated fields, per 100 fields: fdem-9b 0.91, fdem-4b 1.17, then NuExtract3 1.54. fdem-9b is also below Gemma 4 31B (2.27) and GPT-6 Luna (1.70); Claude Haiku is at 0.76.
- **Every answer can be checked.** Each field comes with where its value appears in the text, a reason when it is empty, and a confidence score, so doubtful answers can go to a person.

![Wrong or invented values per 100 fields](docs/images/results.svg)

No model was trained on these documents. Every model answered the same ones, and answers that did not match the expected answer were judged by reviewers who did not know which model wrote them. Full tables, Chinese and Japanese, and known limits: [docs/results.md](docs/results.md).

## Models

| Model | Base | Weights | Pick it when |
|---|---|---|---|
| [fdem-9b](https://huggingface.co/davidleitw/fdem-9b) | Qwen3.5-9B | 19.3 GB | By default |
| [fdem-4b](https://huggingface.co/davidleitw/fdem-4b) | Qwen3.5-4B | 9.3 GB | The 9B does not fit your GPU, or many documents share one field list |

Both read text and page images. Field names must be English; the document and the answers can be in any language.

## Quick start

Needs Python 3.12 and an NVIDIA GPU on Linux. All published numbers were measured on one RTX 5090 (32 GB).

```bash
git clone https://github.com/davidleitw/fdem && cd fdem
pip install . vllm==0.33.0
hf download davidleitw/fdem-9b --local-dir fdem-9b
MODEL_DIR=fdem-9b ./examples/serve_vllm.sh        # vLLM on :8091, the fdem API on :8000
```

Send the document text in `state`, and the fields you want:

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

The response, shortened:

```json
{
  "answers":      {"invoice_number": "INV-1042", "invoice_date": "2026-04-17", "total_due": 3480, "due_date": null},
  "null_reasons": {"due_date": "not_stated"},
  "spans":        {"invoice_number": [[8, 16]], "invoice_date": [[54, 64]], "total_due": [[79, 84]]},
  "checked":      {"invoice_number": "text", "invoice_date": "text", "total_due": "text", "due_date": "text"}
}
```

The invoice gives no due date, so `due_date` is null with reason `not_stated`. `NT$3,480` became the number 3480. `spans` gives each value's character offsets in `state`.

## Documentation

- [docs/api.md](docs/api.md): every request and response key, images and PDFs, the Python library, examples, and the prompt cache.
- [docs/results.md](docs/results.md): all benchmark tables, fdem-9b against fdem-4b, and known limits.
- [benchmark/README.md](benchmark/README.md): the benchmark data, scoring, and how to rerun every model.
- [docs/roadmap.md](docs/roadmap.md): what is under consideration.

## Development

```bash
pip install -e . pytest
python -m pytest            # no GPU or model weights needed
```

## Questions and bug reports

Open an [issue](https://github.com/davidleitw/fdem/issues). To have a benchmark document removed, open an issue too.

## Licence

Code and weights are under Apache-2.0 ([LICENSE](LICENSE)), the same licence as the Qwen3.5 base models. The benchmark documents keep their sources' licences, listed in [benchmark/README.md](benchmark/README.md#sources-and-licences).
