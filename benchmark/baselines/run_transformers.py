"""Run a baseline in-process with Hugging Face Transformers on one GPU and write an answers file.

Models: llm-jp-4.1-8b, granite-4.2-8b, lfm2-1.2b-extract (all parts), and nuextract3 and gemma-4-e4b (the published
runs used this engine for drcd and jawildtext only). Every row is sent as its text, image rows included (OCR text).
Prompts are sorted by length and batched (at most --batch-size, at most 32,768 prompt tokens per batch), never mixing
English, drcd and jawildtext rows, as the original runs did. A batch that fails is retried one document at a time; a
document that still fails is written with all answers null.

Usage: python benchmark/baselines/run_transformers.py MODEL OUT.jsonl [--parts P1,P2] [--batch-size 8] [--device cuda]
"""
import argparse
import gc
import json
from itertools import groupby

import common
from fdem import extract

TOKEN_BUDGET = 32768
LFM2_SYSTEM = ("Identify and extract information matching the following schema.\n"
               "Return data as a JSON object. Missing data should be omitted.\n\n")
TEMPLATE_KWARGS = {"granite-4.2-8b": {"enable_thinking": False}, "gemma-4-e4b": {"enable_thinking": False},
                   "llm-jp-4.1-8b": {"reasoning_effort": "low"}}  # llm-jp has no switch to turn thinking off


def chat(model, row, tokenizer):
    """(messages, chat-template keyword arguments) for a row, before the chat template is applied."""
    fields, state = row["fields"], row["state"]
    if model in TEMPLATE_KWARGS:  # fdem-9b's prompt
        return extract.build_messages(tokenizer, state, fields, common.PROMPT), TEMPLATE_KWARGS[model]
    if model == "nuextract3":  # the maker's format; same template as run_server.py
        from run_server import nu_template
        instructions = "\n".join(f"{name}: {spec['instructions']}" for name, spec in fields.items()
                                 if spec.get("instructions"))
        return ([{"role": "user", "content": extract.neutralize(state, tokenizer)}],
                {"template": json.dumps(nu_template(fields), ensure_ascii=False),
                 "instructions": instructions or None, "enable_thinking": False})
    if model == "lfm2-1.2b-extract":  # the maker's system prompt, then one "name: instructions" line per field
        system = LFM2_SYSTEM + "\n".join(f"{name}: {spec.get('instructions') or ''}".rstrip()
                                         for name, spec in fields.items())
        return [{"role": "system", "content": system},
                {"role": "user", "content": extract.neutralize(state, tokenizer)}], {}
    raise ValueError(f"not a Transformers model: {model}")


def prompt(model, row, tokenizer):
    messages, kwargs = chat(model, row, tokenizer)
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, **kwargs)


def batches(lengths, batch_size):
    """Indexes sorted by prompt length, cut into batches of at most batch_size and TOKEN_BUDGET padded tokens."""
    out, current = [], []
    for i in sorted(range(len(lengths)), key=lambda i: lengths[i]):
        if current and ((len(current) + 1) * lengths[i] > TOKEN_BUDGET or len(current) == batch_size):
            out.append(current)
            current = []
        current.append(i)
    return out + ([current] if current else [])


def generate(model, tokenizer, prompts, max_new, sample, keep_special):
    """Left-padded batch generation; on out-of-memory the batch is split in two."""
    import torch

    tokenizer.padding_side = "left"
    inputs = tokenizer(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
    sampling = ({"do_sample": True, "temperature": 0.2, "top_p": 1.0, "top_k": 0} if sample else
                {"do_sample": False, "temperature": None, "top_p": None, "top_k": None})
    out_of_memory = False
    try:
        with torch.no_grad():
            output = model.generate(**inputs, max_new_tokens=max_new, pad_token_id=tokenizer.pad_token_id, **sampling)
    except torch.cuda.OutOfMemoryError:
        if len(prompts) == 1:
            raise
        out_of_memory = True
    if out_of_memory:  # split outside the except block, so the failed batch's tensors can be freed
        del inputs
        gc.collect()
        torch.cuda.empty_cache()
        half = len(prompts) // 2
        return (generate(model, tokenizer, prompts[:half], max_new, sample, keep_special) +
                generate(model, tokenizer, prompts[half:], max_new, sample, keep_special))
    rows = output[:, inputs.input_ids.shape[1]:]
    if keep_special:  # llm-jp: its final channel is marked by special tokens
        return [tokenizer.decode(row, skip_special_tokens=False).replace(tokenizer.pad_token, "") for row in rows]
    return [tokenizer.decode(row, skip_special_tokens=True) for row in rows]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", choices=("llm-jp-4.1-8b", "granite-4.2-8b", "lfm2-1.2b-extract", "nuextract3",
                                          "gemma-4-e4b"))
    common.add_common_arguments(parser)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args(argv)
    rows = common.load(args.data, args.parts, args.out)

    import torch
    from transformers import AutoModelForCausalLM, AutoModelForMultimodalLM, AutoTokenizer

    repo, revision = common.MODELS[args.model]
    tokenizer = AutoTokenizer.from_pretrained(repo, revision=revision, trust_remote_code=args.model == "llm-jp-4.1-8b")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    loader = AutoModelForMultimodalLM if args.model == "gemma-4-e4b" else AutoModelForCausalLM
    model = loader.from_pretrained(repo, revision=revision, dtype=torch.bfloat16, device_map=args.device).eval()
    max_new = 4096 if args.model == "llm-jp-4.1-8b" else common.MAX_NEW
    sample = args.model == "nuextract3"  # the maker's temperature 0.2; no seed was set in the published run
    keep_special = args.model == "llm-jp-4.1-8b"

    writer = common.Writer(args.out)
    failed = 0
    for _, grouped in groupby(sorted(rows, key=common.group), key=common.group):
        grouped = list(grouped)
        prompts = [prompt(args.model, row, tokenizer) for row in grouped]
        lengths = [len(tokenizer(p, add_special_tokens=False).input_ids) for p in prompts]
        todo = batches(lengths, args.batch_size)
        for n, batch in enumerate(todo, 1):
            try:
                texts = generate(model, tokenizer, [prompts[i] for i in batch], max_new, sample, keep_special)
            except Exception as error:  # retry the batch one document at a time
                print(f"  batch {n}/{len(todo)} failed ({type(error).__name__}: {error}); retrying singly", flush=True)
                gc.collect()
                torch.cuda.empty_cache()
                texts = []
                for i in batch:
                    try:
                        texts += generate(model, tokenizer, [prompts[i]], max_new, sample, keep_special)
                    except Exception as single:
                        gc.collect()
                        torch.cuda.empty_cache()
                        texts.append(single)
            for i, text in zip(batch, texts):
                row = grouped[i]
                if isinstance(text, Exception):
                    failed += 1
                    writer.write(common.answer_line(row, {}, None, error=f"{type(text).__name__}: {text}"))
                else:
                    writer.write(common.answer_line(row, common.read_answer(args.model, text, row["fields"]), text))
            print(f"  batch {n}/{len(todo)} ({len(batch)} documents)", flush=True)
    writer.close()
    print(f"done: {len(rows)} written, {failed} failed (written with null answers)")


if __name__ == "__main__":
    main()
