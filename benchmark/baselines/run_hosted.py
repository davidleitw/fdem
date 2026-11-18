"""Run a hosted model over HTTP and write an answers file.

Models and their keys (environment variables):
  claude-haiku, claude-sonnet  CLAUDE_API_KEY                               image rows: the page image; text rows: the text
  gpt-6-luna                   OPENAI_API_KEY                               image rows: the page image; text rows: the text
  clairic                      CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN  every row: the text (OCR text on image rows)
A request is retried on HTTP 429, 5xx and network errors. A request that still fails is not written; run the same
command again to retry it.

Usage: python benchmark/baselines/run_hosted.py MODEL OUT.jsonl [--parts P1,P2] [--workers 4]
"""
import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import common
from fdem import extract
from fdem.grounding import month_days_in, years_in

MAX_OUT = 8192
CLAUDE_IMAGE_LIMIT = 5 * 1024 * 1024  # bytes of base64 per image
KEYS = {"claude-haiku": ("CLAUDE_API_KEY",), "claude-sonnet": ("CLAUDE_API_KEY",), "gpt-6-luna": ("OPENAI_API_KEY",),
        "clairic": ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")}


# ---- Claude and GPT: fdem-9b's prompt, sent as written (not neutralized), sampling at the provider's defaults ----

def chat_request(model, row, key):
    """(url, headers, body) for one row."""
    system, template = extract.PROMPTS[common.PROMPT]
    fields_json = extract.fields_json(row["fields"])
    if row["image"]:  # the image takes the material's place in the user message
        data, mime = common.image_bytes(row)
        encoded = base64.b64encode(data).decode("ascii")
        if model == "gpt-6-luna":
            image = {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}", "detail": "high"}}
        else:
            if len(encoded) > CLAUDE_IMAGE_LIMIT:
                raise ValueError(f"{row['image']} is over the Claude API's 5 MB base64 image limit")
            image = {"type": "image", "source": {"type": "base64", "media_type": mime, "data": encoded}}
        head, tail = template.split("{state}")
        user = [{"type": "text", "text": head}, image, {"type": "text", "text": tail.format(fields=fields_json)}]
    else:
        user = template.format(state=row["state"], fields=fields_json)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    if model == "gpt-6-luna":
        return ("https://api.openai.com/v1/chat/completions", {"Authorization": f"Bearer {key}"},
                {"model": "gpt-6-luna", "messages": messages, "reasoning_effort": "none",
                 "response_format": {"type": "json_object"}, "max_completion_tokens": MAX_OUT})
    # Haiku's thinking is off; Sonnet does not accept "disabled", so it gets the lowest setting it takes.
    thinking = {"type": "disabled"} if model == "claude-haiku" else {"type": "between_tools"}
    return ("https://api.anthropic.com/v1/messages", {"x-api-key": key, "anthropic-version": "2026-10-21"},
            {"model": "claude-haiku-5-5" if model == "claude-haiku" else "claude-sonnet-5-5", "max_tokens": MAX_OUT,
             "system": system, "messages": messages[1:], "thinking": thinking})


def chat_text(model, response):
    if model == "gpt-6-luna":
        return response["choices"][0]["message"].get("content") or ""
    return "".join(block["text"] for block in response["content"] if block["type"] == "text")


# ---- Clairic: one request with every field's schema; answers rewritten in the benchmark's notation ----

SCALARS = {"text", "number", "date", "time", "datetime", "duration"}
LIST_ITEMS = {None, "text", "number", "date"}
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.\-]{0,63}")  # field names the API accepts
ISO_DURATION = re.compile(r"P(?:([\d.]+)Y)?(?:([\d.]+)M)?(?:([\d.]+)W)?(?:([\d.]+)D)?"
                          r"(?:T(?:([\d.]+)H)?(?:([\d.]+)M)?(?:([\d.]+)S)?)?")
UNITS = ["years", "months", "weeks", "days", "hours", "minutes", "seconds"]
SECONDS = [365 * 86400, 30 * 86400, 7 * 86400, 86400, 3600, 60, 1]
UNIT_SECONDS = dict(zip(UNITS, SECONDS))


def supported(spec):
    items = spec.get("items")
    return spec["type"] in SCALARS or spec["type"] == "list" and not isinstance(items, dict) and items in LIST_ITEMS


def clairic_names(fields):
    """Our field name -> a name the API accepts ("Application date" -> "Application_date"), never colliding."""
    taken, names = {name for name in fields if NAME.fullmatch(name)}, {}
    for name in fields:
        if NAME.fullmatch(name):
            names[name] = name
            continue
        base = re.sub(r"[^A-Za-z0-9_.\-]", "_", name)
        base = (base if re.match(r"[A-Za-z_]", base) else "_" + base)[:64]
        candidate, n = base, 2
        while candidate in taken:
            candidate, n = f"{base[:64 - len(str(n)) - 1]}_{n}", n + 1
        names[name] = candidate
        taken.add(candidate)
    return names


def duration_unit(gold):
    """A duration is asked in the unit of the gold's smallest part (one unit finer when it is fractional)."""
    match = ISO_DURATION.fullmatch(gold) if isinstance(gold, str) and gold not in ("P", "PT") else None
    parts = [(index, value) for index, value in enumerate(match.groups()) if value] if match else []
    if not parts:
        return "minutes"
    index, value = parts[-1]
    return UNITS[min(index + (not float(value).is_integer()), len(UNITS) - 1)]


def clairic_fields(row):
    """(the fields Clairic takes, the request's field schemas under the API's names)."""
    keep = {name: spec for name, spec in row["fields"].items() if supported(spec)}
    names = clairic_names(keep)
    schema = {
        names[name]: {"type": spec["type"]}
        | ({"items": spec.get("items") or "text"} if spec["type"] == "list" else {})
        | ({"unit": duration_unit(row["gold"].get(name)), "decimals": 2} if spec["type"] == "duration" else {})
        | ({"instructions": spec["instructions"]} if spec.get("instructions") else {})
        for name, spec in keep.items()
    }
    return keep, schema


def clairic_request(row, account_id, token):
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/cloudflare/clairic"
    return url, {"Authorization": f"Bearer {token}"}, {"model": "clairic", "state": row["state"],
                                                        "fields": clairic_fields(row)[1]}


def iso_seconds(text):
    match = ISO_DURATION.fullmatch(text) if isinstance(text, str) and text not in ("P", "PT") else None
    return sum(float(value) * seconds for value, seconds in zip(match.groups(), SECONDS) if value) if match else None


def iso_duration(seconds):
    if seconds % 86400 == 0 and seconds >= 86400:
        return f"P{int(seconds // 86400)}D"
    hours, rest = divmod(seconds, 3600)
    minutes, remainder = divmod(rest, 60)
    return "PT" + "".join(f"{value:g}{unit}" for value, unit in ((hours, "H"), (minutes, "M"), (remainder, "S"))
                          if value) if seconds else "PT0S"


def notation(kind, gold, value):
    """One Clairic value in the benchmark's notation. This READS THE GOLD: a value equal to the gold up to notation
    becomes the gold itself, so notation alone never counts against Clairic. It can only raise Clairic's score."""
    if value is None:
        return None
    if kind == "number" and isinstance(value, float) and value.is_integer():
        return int(value)
    if kind in ("time", "datetime") and isinstance(value, str) and value.endswith(":00") and value.count(":") == 2:
        return value[:-3]
    if kind == "duration" and isinstance(value, (int, float)):
        return gold if iso_seconds(gold) == value else iso_duration(value)
    # An ISO date whose month and day match a gold written without a year becomes that gold.
    if (kind == "date" and isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", value)
            and isinstance(gold, str) and not years_in(gold)
            and (int(value[5:7]), int(value[8:10])) in month_days_in(gold)):
        return gold
    # An ISO date that is one reading of an ambiguous numeric gold (5/8/2024) becomes that gold.
    if (kind == "date" and isinstance(value, str) and isinstance(gold, str)
            and (match := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", gold))
            and value in {f"{match[3]}-{int(month):02d}-{int(day):02d}"
                          for month, day in ((match[1], match[2]), (match[2], match[1]))}):
        return gold
    return value


def clairic_value(spec, gold, got):
    """A field's answer from the API's {"value", "unit"} for it."""
    value = got.get("value") if got else None
    if spec["type"] == "duration" and isinstance(value, (int, float)):
        value *= UNIT_SECONDS[got.get("unit") or "seconds"]
    if spec["type"] != "list" or not isinstance(value, list):
        return notation(spec["type"], gold, value)
    golds = gold if isinstance(gold, list) and len(gold) == len(value) else [None] * len(value)
    return [notation(spec.get("items") or "text", one_gold, one_value) for one_gold, one_value in zip(golds, value)]


def clairic_answers(row, got):
    """got: the API's answers under our field names. Returns (answers, fields Clairic does not take)."""
    keep, _ = clairic_fields(row)
    return ({name: clairic_value(spec, row["gold"].get(name), got.get(name)) for name, spec in keep.items()},
            sorted(set(row["fields"]) - set(keep)))


# ---- HTTP ----

def post(url, headers, body, attempts, timeout, ascii_only=False):
    """POST with retries on 429, 5xx and network errors, waiting 10, 20, 40... seconds."""
    data = json.dumps(body, ensure_ascii=ascii_only).encode()
    error = None
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(url, data=data, method="POST", headers=headers | {
            "Content-Type": "application/json", "User-Agent": "fdem-benchmark/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as response:
            error = f"HTTP {response.code}: {response.read().decode(errors='replace')[:300]}"
            if response.code != 429 and response.code < 500:
                break
        except (urllib.error.URLError, TimeoutError) as network:
            error = str(network)
        if attempt < attempts:
            time.sleep(5 * 2 ** attempt)
    raise RuntimeError(error)


def run(model, row, env):
    if model == "clairic":
        if not clairic_fields(row)[0]:
            got = {}
        else:
            url, headers, body = clairic_request(row, env["CLOUDFLARE_ACCOUNT_ID"], env["CLOUDFLARE_API_TOKEN"])
            result = post(url, headers, body, attempts=4, timeout=180, ascii_only=True)["result"]
            back = {api: name for name, api in clairic_names(clairic_fields(row)[0]).items()}
            got = {back.get(key, key): value for key, value in (result.get("answers") or {}).items()}
        answers, skipped = clairic_answers(row, got)
        skipped = [name for name in skipped if name in row["gold"]]
        return common.answer_line(row, answers, got, **({"skipped_fields": skipped} if skipped else {}))
    url, headers, body = chat_request(model, row, env[KEYS[model][0]])
    text = chat_text(model, post(url, headers, body, attempts=5, timeout=300))
    return common.answer_line(row, common.read_answer(model, text, row["fields"]), text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", choices=KEYS)
    common.add_common_arguments(parser)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    env = {name: os.environ.get(name) for name in KEYS[args.model]}
    if not all(env.values()):
        sys.exit(f"set {' and '.join(KEYS[args.model])} in the environment first")

    rows = common.load(args.data, args.parts, args.out)
    writer, failed = common.Writer(args.out), 0
    with ThreadPoolExecutor(args.workers) as pool:
        jobs = {pool.submit(run, args.model, row, env): row["id"] for row in rows}
        for n, job in enumerate(as_completed(jobs), 1):
            try:
                writer.write(job.result())
            except Exception as error:  # not written, so a rerun retries it
                failed += 1
                print(f"  {jobs[job]}: {type(error).__name__}: {error}"[:300], flush=True)
            if n % 20 == 0:
                print(f"  {n}/{len(rows)}", flush=True)
    writer.close()
    print(f"done: {len(rows) - failed} written, {failed} failed" + ("; run again to retry them" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
