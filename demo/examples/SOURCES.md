# Example sources

`presets.json` holds the five presets shown in the demo. The two text presets come from this repository's `examples/` (Apache-2.0); each adds fields that are not in the original request so the demo shows empty and unresolved answers. The three page images are core-half documents of the [fdem benchmark](https://huggingface.co/datasets/davidleitw/fdem-benchmark), copied unchanged (same SHA-256 as `benchmark/images.sha256`), with the field lists from `benchmark/data/core.jsonl` (the business page's instructions are reworded for visitors).

| File | Benchmark id | Source | Licence |
|---|---|---|---|
| `receipt-la-poire.jpg` | `rs-fcc6887343f8` | [ReceiptSense](https://huggingface.co/datasets/abdoelsayed/CORU) (CORU), receipt photo, image unchanged | CC BY 4.0 in its card metadata, MIT in its card text |
| `form-ll-ad01.png` | `llad01-office-01` | UK Companies House form LL AD01 (GOV.UK), filled with fictional values for the fdem benchmark | Open Government Licence v3.0 |
| `schedule-i-990.png` | `eb-sched-i-rotary-club-ty2024` | [LlamaIndex ExtractBench](https://huggingface.co/datasets/llamaindex/ExtractBench), business PDF page rendered as an image | Apache-2.0 |

Contains public sector information licensed under the Open Government Licence v3.0.

To have an example removed, open an issue at https://github.com/davidleitw/fdem/issues.
