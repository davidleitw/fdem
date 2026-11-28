# Roadmap

What v0.1.0 includes, what it leaves out and why, and what is under consideration. Nothing under consideration is scheduled. Open an [issue](https://github.com/davidleitw/fdem/issues) to say which item matters to you.

## In v0.1.0

- fdem-4b and fdem-9b as merged bf16 weights, with their prompt versions recorded in `fdem.json`.
- Compressed variants, each scored on both benchmark sets: FP8 for vLLM, GGUF Q8_0 and Q4_K_M for llama.cpp (with Ollama Modelfiles), MLX 4-bit and 8-bit for Apple Silicon.
- The Python package: `Extractor` with vLLM, Transformers and a generic OpenAI-compatible backend; `extract_many`; `fields_from_json_schema` and `fields_from_pydantic`; the HTTP server with an OpenAPI description.
- The benchmark: held-back half (15 models) and real-usage set (6 models), with answers, verdicts and the scorer.

## Left out of v0.1.0

| Item | Why not now |
|---|---|
| Whole-PDF extraction (every page, merged into one answer) | Merging needs rules for values found on several pages, conflicting values and tables that continue across pages, and a multi-page test set to check them. The benchmark has single pages only. Today: one request per page. |
| AWQ and GPTQ quantization | Each format needs its own benchmark run before it can be published, and FP8, GGUF and MLX already cover vLLM, llama.cpp, Ollama, LM Studio and Macs. |
| A PyPI package | The name `fdem` is taken on PyPI and a new name is not chosen. Install from the repository. |
| A Hugging Face Space (live demo) | The Gradio app is ready in `demo/`; the Space goes up after the repositories are public. Locally, `cd demo && FDEM_DEMO_MOCK=1 python app.py` runs it with canned answers. |
| Docker image and notebook | Not built yet; the quick start and `examples/serve_vllm.sh` cover the same path. |

## Under consideration

Each item ships only if it passes the check named with it.

- **Fewer blanks without more invented values,** mostly on filled US government forms, receipt identifiers and long text values, by training on more real documents of those kinds. The held-back half and the real-usage set are published, so a new model would be judged on new documents, published with it.
- **Flag blanks worth a second look.** Mark an empty field when the model gave a low probability to leaving it empty. When the model was made to answer at its own blanks, most fields the document does state came out right, but forcing an answer at every blank also fills many empty fields. So the flag ships only if a threshold separates the two.
- **Checks across fields.** Rules in the request, such as `subtotal + tax == total` or `invoice_date <= due_date`. Failed rules are reported; answers are not changed.
- **Answer agreement.** Sample several answers in one request and keep a value only when most agree. It ships only if it lowers wrong answers without losing many right ones.
- **Nested schemas and choice fields.** Deeper nesting, enums and booleans are refused today because the models were not trained on them.
- **Integrations** (LangChain, LlamaIndex): the HTTP API and OpenAPI description cover them for now.
