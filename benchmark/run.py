"""Answer the exam with an fdem model behind a vLLM server and write an answers file for score.py.

Rows with a page image are asked with the image alone; other rows with their text, as in the published runs.
Answers are the model's parsed JSON (with the general-v8-en type contract), before the API's source check and
conversions; score.py counts an empty string or list as left empty. Finished documents are skipped on a rerun.

Usage: python benchmark/run.py MODEL_DIR OUT.jsonl [--data data/held-back.jsonl] [--server-kind vllm|chat]
       [--server-url URL] [--concurrency 8]
Images must be unpacked under benchmark/images/ (see README).
"""
import argparse
import json
import mimetypes
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Running this file directly sets sys.path[0] to benchmark/, so prefer the
# checkout containing this runner over an older installed fdem package.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fdem import extract
from fdem.serve import prompt_version_of

HERE = ROOT / "benchmark"


def answer(row, model, tokenizer, prompt, device="vllm", image_root=HERE):
    if row.get("image"):
        path = Path(image_root) / row["image"]
        result = extract.extract_image(model, tokenizer, "", row["fields"], path.read_bytes(),
                                       mimetypes.guess_type(path.name)[0], prompt)
    else:
        result = extract.extract(model, tokenizer, device, row["state"], row["fields"], prompt)
    answers = result["answers"] or {}
    return {"id": row["id"], "answers": {f: answers.get(f) for f in row["fields"]}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model_dir")
    parser.add_argument("out", type=Path)
    parser.add_argument("--data", type=Path, default=HERE / "data/held-back.jsonl")
    parser.add_argument("--server-kind", choices=["vllm", "chat"], default="vllm")
    parser.add_argument("--server-url", "--vllm-url", dest="server_url",
                        help="server base URL (default depends on --server-kind)")
    parser.add_argument("--server-model", help="served chat model id; otherwise discover it from /v1/models")
    parser.add_argument("--chat-server-kind", choices=extract.CHAT_SERVER_KINDS, default="chat",
                        help="provider-specific chat controls (default: generic OpenAI-compatible)")
    parser.add_argument("--chat-kwargs", type=json.loads, default=None,
                        help="JSON object of additional chat request fields")
    parser.add_argument("--chat-api-key")
    parser.add_argument("--image-root", type=Path, default=HERE,
                        help="directory joined with each row image path (default: benchmark)")
    parser.add_argument("--concurrency", type=int, default=8)
    args = parser.parse_args()

    prompt = prompt_version_of(args.model_dir)
    if args.chat_kwargs is not None and not isinstance(args.chat_kwargs, dict):
        parser.error("--chat-kwargs must be a JSON object")
    if args.server_kind == "vllm":
        tokenizer, model = extract.load_model(args.model_dir, "vllm", args.server_url or extract.VLLM_URL)
        device = "vllm"
    else:
        tokenizer, model = extract.load_model(
            args.model_dir, "chat", chat_url=args.server_url or extract.CHAT_URL,
            chat_model=args.server_model, chat_server_kind=args.chat_server_kind,
            chat_kwargs=args.chat_kwargs, chat_api_key=args.chat_api_key)
        device = "chat"
    rows = [json.loads(line) for line in args.data.read_text(encoding="utf-8").splitlines() if line.strip()]
    done = set()
    if args.out.exists():
        done = {json.loads(line)["id"] for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()}
    todo = [r for r in rows if r["id"] not in done]
    lock = threading.Lock()
    with open(args.out, "a", encoding="utf-8") as out, ThreadPoolExecutor(args.concurrency) as pool:
        for i, line in enumerate(pool.map(lambda r: answer(r, model, tokenizer, prompt, device, args.image_root), todo), 1):
            with lock:
                out.write(json.dumps(line, ensure_ascii=False) + "\n")
                out.flush()
            if i % 50 == 0 or i == len(todo):
                print(f"{i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
