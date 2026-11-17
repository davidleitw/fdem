"""Extract without the HTTP server, through the fdem Python library.

python library_example.py invoice.json                          # vLLM server at VLLM_URL
python library_example.py invoice.json --backend transformers   # in-process PyTorch (pip install "fdem[torch] @ git+https://github.com/davidleitw/fdem")
python library_example.py fields.json --image page.png          # a page image (vLLM backend only)
MODEL_DIR must point at the model directory.
"""

import argparse
import json
import os
from pathlib import Path

from fdem import Extractor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("request", help="a JSON request: fields, and state for text input")
    parser.add_argument("--image", help="PNG, JPEG or WebP page to read instead of (or with) state")
    parser.add_argument("--backend", choices=["vllm", "transformers"], default="vllm")
    args = parser.parse_args()

    request = json.loads(Path(args.request).read_text(encoding="utf-8"))
    if args.image:
        request["image"] = Path(args.image).read_bytes()
    model_dir = os.environ["MODEL_DIR"]
    if args.backend == "vllm":
        extractor = Extractor.vllm(model_dir, vllm_url=os.environ.get("VLLM_URL", "http://127.0.0.1:8091"))
    else:
        extractor = Extractor.transformers(model_dir)
    print(json.dumps(extractor.extract(**request), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
