"""Run GLiNER2.5-multi (span extraction) and write an answers file. Needs the gliner2 package, see README.

Every row is sent as its text, image rows included (OCR text). Each field is a label whose description is the field's
instructions (or its name). Spans become answers: a list field gets every span in reading order, any other field
its highest-confidence span, and a number field the first number in that span; no span is null.

Usage: python benchmark/baselines/run_gliner.py OUT.jsonl [--parts P1,P2] [--device cuda]
"""
import argparse
import json

import common


def from_spans(fields, found):
    answer = {}
    for name, spec in fields.items():
        spans = sorted(found.get(name) or [], key=lambda span: span.get("start", 0))
        if spec["type"] == "list":
            answer[name] = [span["text"] for span in spans] or None
            continue
        best = max(spans, key=lambda span: span.get("confidence", 0))["text"] if spans else None
        answer[name] = common.to_number(best) if spec["type"] == "number" else best
    return answer


def read_spans(row, found):
    """The answers from GLiNER's spans, through the same parser as every other model."""
    text = json.dumps(from_spans(row["fields"], found), ensure_ascii=False)
    return common.read_answer("gliner2.5-multi", text, row["fields"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_common_arguments(parser)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args(argv)
    rows = common.load(args.data, args.parts, args.out)

    from gliner2 import AutoExtractor
    from huggingface_hub import snapshot_download

    repo, revision = common.MODELS["gliner2.5-multi"]
    model = AutoExtractor.from_pretrained(snapshot_download(repo, revision=revision), map_location=args.device)
    writer = common.Writer(args.out)
    for n, row in enumerate(rows, 1):
        labels = {name: spec.get("instructions") or name for name, spec in row["fields"].items()}
        found = model.extract_entities_long(row["state"], labels, include_confidence=True, include_spans=True)["entities"]
        writer.write(common.answer_line(row, read_spans(row, found), found))
        if n % 50 == 0:
            print(f"  {n}/{len(rows)}", flush=True)
    writer.close()
    print(f"done: {len(rows)} written")


if __name__ == "__main__":
    main()
