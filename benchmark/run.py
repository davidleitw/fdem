"""Answer the exam with an fdem model behind a vLLM server and write an answers file for score.py.

Rows with a page image are asked with the image alone; other rows with their text, as in the published runs.
Answers are the model's parsed JSON (with the general-v8-en type contract), before the API's source check and
conversions; an empty string or list counts as left empty. Finished documents are skipped on a rerun.

Usage: python benchmark/run.py MODEL_DIR OUT.jsonl [--data data/held-back.jsonl] [--vllm-url URL] [--concurrency 8]
Images must be unpacked under benchmark/images/ (see README).
"""
import argparse
import json
import mimetypes
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fdem import extract
from fdem.serve import prompt_version_of

HERE = Path(__file__).resolve().parent


def answer(row, model, tokenizer, prompt, image_prompt):
    if row.get("image"):
        path = HERE / row["image"]
        result = extract.extract_image(model, tokenizer, "", row["fields"], path.read_bytes(),
                                       mimetypes.guess_type(path.name)[0], image_prompt)
    else:
        result = extract.extract(model, tokenizer, "vllm", row["state"], row["fields"], prompt)
    answers = result["answers"] or {}
    return {"id": row["id"], "answers": {f: None if answers.get(f) in ("", []) else answers.get(f) for f in row["fields"]}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model_dir")
    parser.add_argument("out", type=Path)
    parser.add_argument("--data", type=Path, default=HERE / "data/held-back.jsonl")
    parser.add_argument("--vllm-url", default=extract.VLLM_URL)
    parser.add_argument("--concurrency", type=int, default=8)
    args = parser.parse_args()

    prompt = prompt_version_of(args.model_dir)
    image_prompt = prompt if prompt in extract.CONTRACT_PROMPTS else extract.IMAGE_PROMPT_VERSION
    tokenizer, model = extract.load_model(args.model_dir, "vllm", args.vllm_url)
    rows = [json.loads(line) for line in args.data.read_text(encoding="utf-8").splitlines() if line.strip()]
    done = set()
    if args.out.exists():
        done = {json.loads(line)["id"] for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()}
    todo = [r for r in rows if r["id"] not in done]
    lock = threading.Lock()
    with open(args.out, "a", encoding="utf-8") as out, ThreadPoolExecutor(args.concurrency) as pool:
        for i, line in enumerate(pool.map(lambda r: answer(r, model, tokenizer, prompt, image_prompt), todo), 1):
            with lock:
                out.write(json.dumps(line, ensure_ascii=False) + "\n")
                out.flush()
            if i % 50 == 0 or i == len(todo):
                print(f"{i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
