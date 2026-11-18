"""Shared pieces of the baseline runners: pinned models, reading rows, page images, output parsing and answer lines.

Every runner writes one JSON line per document: {"id", "answers", "raw"}. "answers" holds one value per gold field,
as published in benchmark/answers/; "raw" is the model's output before parsing, kept for audit (score.py reads only
"answers"). A line with "error" is a request that failed for good; its answers are all null, as in the published runs.
"""
import base64
import json
import re
import threading
from pathlib import Path

from fdem import extract

BENCH = Path(__file__).resolve().parents[1]
PROMPT = "general-v7-en"  # fdem-9b's prompt, given to every chat model in the comparison
MAX_NEW = 1024
GROUPS = {"drcd": "drcd", "jawildtext": "jawildtext"}  # every other part is English

# Hugging Face repository and the revision that was run.
MODELS = {
    "qwen3.5-4b": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"),
    "qwen3.5-9b": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a"),
    "nuextract3": ("numind/NuExtract3", "c99dc8f5641b866aa0192b6ea78f84bf9f3535f1"),
    "gemma-4-e4b": ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"),
    "gemma-4-31b": ("google/gemma-4-31B-it-qat-q4_0-gguf", "59dde24573e7e61570dba08b18a2e1fe246955ed"),
    "llm-jp-4.1-8b": ("llm-jp/llm-jp-4.1-8b-thinking", "7c19bc90e49b717381e4f474ee95964c05217a28"),
    "granite-4.2-8b": ("ibm-granite/granite-4.2-8b", "a7042144125ce5ae64f89610e8289647fc000b9a"),
    "lfm2-1.2b-extract": ("LiquidAI/LFM2-1.2B-Extract", "e68bdd9af162cfca7d806b456a7a56406e6194fa"),
    "gliner2.5-multi": ("fastino/gliner2.5-multi-v1", "7b005274e82da37dcf1f5fd9d6a2ef413c6a004c"),
}

# What happens to a model's text before parse_answer, in this order:
#   final: keep the last <|channel|>final<|message|> part ("" when there is none)
#   think: remove the first empty <think></think> or Gemma thought block
#   fence: remove one ``` fence around the whole output
#   numbers: in number fields, replace a string with the first number in it
STEPS = {
    "qwen3.5-4b": (), "qwen3.5-9b": (),
    "nuextract3": ("think", "fence"), "gemma-4-e4b": ("think", "fence"), "gemma-4-31b": ("think", "fence"),
    "granite-4.2-8b": ("think", "fence"), "llm-jp-4.1-8b": ("final", "think", "fence"),
    "lfm2-1.2b-extract": ("think", "fence", "numbers"), "gliner2.5-multi": ("fence",),
    "claude-haiku": ("fence",), "claude-sonnet": ("fence",), "gpt-6-luna": ("fence",),
}
THINK = re.compile(r"\s*<think>\s*</think>\s*|\s*<\|channel>thought\s*<channel\|>\s*")
FENCE = re.compile(r"\s*```[A-Za-z]*\s*(.*?)\s*```\s*", re.S)
FINAL_CHANNEL = re.compile(r"<\|channel\|>final<\|message\|>(.*?)(?:<\|end\|>|<\|return\|>|$)", re.S)
NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
LINE_BREAKS = ("\x85", "\u2028", "\u2029")  # json.dumps escapes the other characters str.splitlines breaks at
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def unfence(text):
    match = FENCE.fullmatch(text)
    return match[1] if match else text


def to_number(value):
    """The first number in a string ("¥3,890" -> 3890); any other value unchanged."""
    match = NUMBER.search(value) if isinstance(value, str) else None
    if match is None:
        return value
    number = match[0].replace(",", "")
    return float(number) if "." in number else int(number)


def numbers(text, fields):
    """LFM2's adjustment: a string in a number field (or a number list) becomes its first number."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return text
    if not isinstance(data, dict):
        return text
    for name, spec in fields.items():
        if name in data and spec["type"] == "number":
            data[name] = to_number(data[name])
        elif name in data and spec["type"] == "list" and spec.get("items") == "number" and isinstance(data[name], list):
            data[name] = [to_number(item) for item in data[name]]
    return json.dumps(data, ensure_ascii=False)


def read_answer(model, text, fields):
    """The model's answers {field: value} from its output text; {} when the output is not a JSON object."""
    steps = STEPS[model]
    if "final" in steps:
        found = FINAL_CHANNEL.findall(text)
        text = found[-1] if found else ""
    if "think" in steps:
        text = THINK.sub("", text, count=1)
    if "fence" in steps:
        text = unfence(text)
    if "numbers" in steps:
        text = numbers(text, fields)
    return extract.parse_answer(text, fields)[0] or {}


def answer_line(row, answers, raw, **extra):
    """One output line. An empty string or empty list states nothing, so it is written as null."""
    values = {name: None if (value := answers.get(name)) in ("", []) else value for name in row["gold"]}
    return {"id": row["id"], "answers": values, "raw": raw} | extra


def group(row):
    """English, drcd or jawildtext: the original runs never mixed them in one batch or one run."""
    return GROUPS.get(row["part"], "en")


def image_bytes(row):
    path = BENCH / row["image"]
    return path.read_bytes(), MIME[path.suffix.lower()]


def data_uri(row):
    data, mime = image_bytes(row)
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def load(data, parts, out):
    """Rows of the data file in the chosen parts that have no line in the output file yet."""
    rows = [json.loads(line) for line in Path(data).read_text(encoding="utf-8").split("\n") if line.strip()]
    if parts:
        unknown = set(parts) - {row["part"] for row in rows}
        if unknown:
            raise SystemExit(f"no rows in these parts: {', '.join(sorted(unknown))}")
        rows = [row for row in rows if row["part"] in parts]
    done = set()
    if Path(out).exists():
        done = {json.loads(line)["id"] for line in Path(out).read_text(encoding="utf-8").split("\n") if line.strip()}
    todo = [row for row in rows if row["id"] not in done]
    print(f"{len(todo)} documents to run ({len(rows) - len(todo)} already in {out})", flush=True)
    return todo


class Writer:
    """Appends lines to the output file from any thread."""

    def __init__(self, path):
        self.file = open(path, "a", encoding="utf-8")
        self.lock = threading.Lock()

    def write(self, line):
        with self.lock:
            text = json.dumps(line, ensure_ascii=False)
            for char in LINE_BREAKS:  # score.py splits lines with str.splitlines, which also breaks at these
                text = text.replace(char, f"\\u{ord(char):04x}")
            self.file.write(text + "\n")
            self.file.flush()

    def close(self):
        self.file.close()


def add_common_arguments(parser):
    parser.add_argument("out", type=Path, help="answers file; documents already in it are skipped")
    parser.add_argument("--data", type=Path, default=BENCH / "data/held-back.jsonl")
    parser.add_argument("--parts", type=lambda s: s.split(","), help="comma-separated parts to run (default: all)")


if __name__ == "__main__":
    fields = {"n": {"type": "number"}, "t": {"type": "text"}}
    assert read_answer("lfm2-1.2b-extract", '```json\n{"n": "¥3,890"}\n```', fields) == {"n": 3890, "t": None}
    assert read_answer("qwen3.5-9b", '```json\n{"n": 1, "t": "x"}\n```', fields) == {}
    assert read_answer("llm-jp-4.1-8b", '<|channel|>analysis<|message|>hm<|end|><|start|>assistant'
                       '<|channel|>final<|message|>{"n": 2, "t": ""}<|return|>', fields) == {"n": 2, "t": ""}
    assert read_answer("gemma-4-31b", '<think>\n</think>\n{"n": 1, "t": "a"}', fields) == {"n": 1, "t": "a"}
    assert answer_line({"id": "d", "gold": {"n": 1, "t": None}}, {"n": [], "t": ""}, "raw") == \
        {"id": "d", "answers": {"n": None, "t": None}, "raw": "raw"}
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        writer = Writer(Path(tmp) / "a.jsonl")
        writer.write({"id": "d", "raw": "a b\x85c"})
        writer.close()
        assert [json.loads(x) for x in (Path(tmp) / "a.jsonl").read_text(encoding="utf-8").splitlines()] == \
            [{"id": "d", "raw": "a b\x85c"}]
    print("ok")
