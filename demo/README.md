---
title: FDEM
emoji: 📄
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 6.32.0
app_file: app.py
python_version: "3.12"
license: apache-2.0
models:
  - davidleitw/fdem-9b
  - davidleitw/fdem-4b
datasets:
  - davidleitw/fdem-benchmark
short_description: Typed fields from a page image, PDF page or text
---

# FDEM demo

Give FDEM a page image, a PDF page or plain text, and a list of fields. Each field comes back typed, with a confidence score and, for text, where in the document it was found. A field the document does not state comes back empty with the reason, instead of a guess.

Hardware: choose **ZeroGPU** in the Space settings. Both models (fdem-9b, the default, and fdem-4b) are loaded on the GPU at startup; each extraction takes a few seconds of the visitor's daily GPU allowance.

Run locally without a GPU, with canned answers for the five examples:

```bash
FDEM_DEMO_MOCK=1 python app.py
```

The example pages and their licences are listed in [examples/SOURCES.md](examples/SOURCES.md). Code and model weights: [github.com/davidleitw/fdem](https://github.com/davidleitw/fdem), Apache-2.0.
