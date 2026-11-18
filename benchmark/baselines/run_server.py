"""Run a baseline served by an OpenAI-compatible server (vLLM or llama.cpp's llama-server) and write an answers file.

Models: qwen3.5-4b, qwen3.5-9b, nuextract3 and gemma-4-e4b on vLLM (an image row is sent as its page image alone, a
text row as its text); gemma-4-31b on llama-server (text only: an image row is sent as its OCR text).
A request that fails is not written; run the same command again to retry it.

Usage: python benchmark/baselines/run_server.py MODEL OUT.jsonl [--parts P1,P2] [--url URL] [--concurrency N]
"""
import argparse
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import common
from fdem import extract

SEED = 20261108  # NuExtract3 samples at temperature 0.2; a fixed seed per request makes vLLM repeat it
DEFAULTS = {  # url, concurrency, timeout in seconds
    "gemma-4-31b": ("http://127.0.0.1:8089", 4, 600),
    "other": ("http://127.0.0.1:8091", 16, 900),
}


def image_part(row):
    return {"type": "image_url", "image_url": {"url": common.data_uri(row)}}


def request(model, row, tokenizer, image=None):
    """The request body without "model" and the fixed vLLM keys. image: the page as an OpenAI content part, or None
    for a text row. tokenizer: the model's own (Gemma 4 E4B's for gemma-4-31b), used only by neutralize."""
    fields, fields_json = row["fields"], extract.fields_json(row["fields"])
    system, template = extract.PROMPTS[common.PROMPT]
    if model == "gemma-4-31b":  # llama-server, text only
        return {"messages": extract.build_messages(tokenizer, row["state"], fields, common.PROMPT),
                "temperature": 0, "max_tokens": common.MAX_NEW, "chat_template_kwargs": {"enable_thinking": False}}
    state = extract.neutralize(row["state"], tokenizer)
    if model in ("qwen3.5-4b", "qwen3.5-9b"):
        if image:
            messages = extract.build_image_messages(tokenizer, "", fields, image, common.PROMPT)
        else:  # only the document text is neutralized here, not the field list
            messages = [{"role": "system", "content": system},
                        {"role": "user", "content": template.format(state=state, fields=fields_json)}]
        # The logprobs were recorded for analysis; they do not change the answer.
        return {"messages": messages, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False},
                "logprobs": True, "top_logprobs": 20, "return_tokens_as_token_ids": True}
    if model == "gemma-4-e4b":
        if image:  # the image comes before the text, and the text keeps an empty material line
            user = extract.neutralize(template.format(state="", fields=fields_json), tokenizer)
            messages = [{"role": "system", "content": system},
                        {"role": "user", "content": [image, {"type": "text", "text": user}]}]
        else:
            messages = extract.build_messages(tokenizer, state, fields, common.PROMPT)
        return {"messages": messages, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
    if model == "nuextract3":  # the maker's format: the document is the only user turn, the fields go to the template
        instructions = "\n".join(f"{name}: {spec['instructions']}" for name, spec in fields.items()
                                 if spec.get("instructions"))
        return {"messages": [{"role": "user", "content": [image] if image else state}],
                "temperature": 0.2, "top_p": 1.0, "top_k": -1, "seed": SEED,
                "chat_template_kwargs": {"template": json.dumps(nu_template(fields), ensure_ascii=False),
                                         "instructions": instructions or None, "enable_thinking": False}}
    raise ValueError(f"not a server model: {model}")


NU_TYPES = {"text": "verbatim-string", "number": "number", "date": "date", "duration": "string"}


def nu_template(fields):
    """NuExtract3's template: each field's type in its own vocabulary, a list as [item type]."""
    return {name: [NU_TYPES[spec.get("items") or "text"]] if spec["type"] == "list" else NU_TYPES[spec["type"]]
            for name, spec in fields.items()}


def body(model, row, tokenizer, served):
    """The full JSON body sent for a row; served is the model id the vLLM server lists (None for llama-server)."""
    image = image_part(row) if row["image"] and model != "gemma-4-31b" else None
    payload = request(model, row, tokenizer, image)
    if model == "gemma-4-31b":
        return payload
    return {"model": served, "max_tokens": common.MAX_NEW, "stream": False, "skip_special_tokens": True} | payload


def post(url, payload, timeout):
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", choices=("qwen3.5-4b", "qwen3.5-9b", "nuextract3", "gemma-4-e4b", "gemma-4-31b"))
    common.add_common_arguments(parser)
    parser.add_argument("--url", help="server address (default 8089 for gemma-4-31b, else 8091 on 127.0.0.1)")
    parser.add_argument("--concurrency", type=int, help="requests in flight (default 4 for gemma-4-31b, else 16)")
    args = parser.parse_args(argv)
    url, concurrency, timeout = DEFAULTS["gemma-4-31b" if args.model == "gemma-4-31b" else "other"]
    url, concurrency = (args.url or url).rstrip("/"), args.concurrency or concurrency
    rows = common.load(args.data, args.parts, args.out)

    from transformers import AutoTokenizer
    repo, revision = common.MODELS["gemma-4-e4b" if args.model == "gemma-4-31b" else args.model]
    tokenizer = AutoTokenizer.from_pretrained(repo, revision=revision)
    served = None
    if args.model != "gemma-4-31b":
        with urllib.request.urlopen(url + "/v1/models", timeout=60) as response:
            served = json.load(response)["data"][0]["id"]

    writer, failed = common.Writer(args.out), 0

    def one(row):
        result = post(url, body(args.model, row, tokenizer, served), timeout)
        text = result["choices"][0]["message"].get("content") or ""
        return common.answer_line(row, common.read_answer(args.model, text, row["fields"]), text)

    with ThreadPoolExecutor(concurrency) as pool:
        jobs = {pool.submit(one, row): row["id"] for row in rows}
        for n, job in enumerate(as_completed(jobs), 1):
            try:
                writer.write(job.result())
            except Exception as error:  # not written, so a rerun retries it
                failed += 1
                print(f"  {jobs[job]}: {type(error).__name__}: {error}"[:300], flush=True)
            if n % 50 == 0:
                print(f"  {n}/{len(rows)}", flush=True)
    writer.close()
    print(f"done: {len(rows) - failed} written, {failed} failed" + ("; run again to retry them" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
