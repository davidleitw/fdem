"""Score answer files on the exam and print one table per language group.

Each field with a value in the gold is right, wrong or blank (left empty); each field the document does not state is
kept empty or filled. An answer counts as right when it equals the gold or one of the row's alternatives after NFKC,
case and whitespace folding (numbers must be equal numbers). Any other filled answer takes its verdict from
verdicts.jsonl (a blind review of every such answer); info_wrong means wrong, any other tier right. A filled answer
with no verdict is reported as unreviewed, never guessed. A {"conflict": [...]} answer counts as left empty. A fill of
an empty field counts as kept empty when its verdict is gold_questionable (the reviewers doubt that the document leaves
it out; the real-usage set reviews fills). Fields listed in an answer line's skipped_fields were not asked and are
left out.

Usage: python benchmark/score.py [ANSWERS.jsonl ...] [--data data/held-back.jsonl] [--verdicts verdicts.jsonl]
With no answer files, every file in benchmark/answers/ is scored (benchmark/answers/real-usage/ for
--data data/real-usage.jsonl).
"""
import argparse
import json
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUPS = {"English": ("receipts", "extractbench", "forms", "varex", "companies-house", "types"),
          "Chinese (DRCD)": ("drcd",), "Japanese (JaWildText)": ("jawildtext",), "Real usage": ("real-usage",)}
ANSWERS = {"real-usage": "answers/real-usage"}  # data file stem -> default answers folder (else answers/)


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def equal(answer, gold):
    if isinstance(answer, str) and isinstance(gold, str):
        def norm(s):
            return " ".join(unicodedata.normalize("NFKC", s).casefold().split())
        return norm(answer) == norm(gold)
    a_number = isinstance(answer, (int, float)) and not isinstance(answer, bool)
    g_number = isinstance(gold, (int, float)) and not isinstance(gold, bool)
    if a_number or g_number:
        return a_number and g_number and answer == gold
    if isinstance(answer, list) and isinstance(gold, list):
        return len(answer) == len(gold) and all(equal(a, g) for a, g in zip(answer, gold))
    return answer == gold


def filled(answer):
    return answer not in (None, "", []) and not (isinstance(answer, dict) and "conflict" in answer)


def verdict_key(set_name, doc, field, answer):
    return json.dumps([set_name, doc, field, answer], ensure_ascii=False, sort_keys=True)


def judge(row, field, answer, verdicts):
    """right / wrong / blank / unreviewed for a field with a gold value; empty_ok / false_fill for an empty one."""
    gold = row["gold"][field]
    if gold is None:
        if not filled(answer):
            return "empty_ok"
        tier = verdicts.get(verdict_key(row["set"], row["id"], field, answer))
        return "empty_ok" if tier == "gold_questionable" else "false_fill"
    if any(equal(answer, g) for g in [gold] + row.get("alternatives", {}).get(field, [])):
        return "right"
    if not filled(answer):
        return "blank"
    tier = verdicts.get(verdict_key(row["set"], row["id"], field, answer))
    return "unreviewed" if tier is None else "wrong" if tier == "info_wrong" else "right"


def group_of(row):
    return next((g for g, parts in GROUPS.items() if row["part"] in parts), None)


def score(rows, answers, verdicts):
    """{group: Counter of outcomes plus docs and docs_all_right}; documents without an answer line are not counted."""
    by_id = {a["id"]: a for a in answers}
    totals = {g: Counter() for g in GROUPS}
    for row in rows:
        line = by_id.get(row["id"])
        group = group_of(row)
        if line is None or group is None:
            continue
        skipped = set(line.get("skipped_fields", ()))
        outcomes = [judge(row, f, line["answers"].get(f), verdicts) for f in row["gold"] if f not in skipped]
        totals[group].update(outcomes)
        totals[group]["docs"] += 1
        totals[group]["docs_all_right"] += all(o in ("right", "empty_ok") for o in outcomes)
    return totals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("answers", nargs="*", type=Path)
    parser.add_argument("--data", type=Path, default=HERE / "data/held-back.jsonl")
    parser.add_argument("--verdicts", type=Path, default=HERE / "verdicts.jsonl")
    args = parser.parse_args()
    rows = read_jsonl(args.data)
    verdicts = {verdict_key(v["set"], v["doc"], v["field"], v["answer"]): v["tier"] for v in read_jsonl(args.verdicts)}
    files = args.answers or sorted((HERE / ANSWERS.get(args.data.stem, "answers")).glob("*.jsonl"))
    results = {f.stem: score(rows, read_jsonl(f), verdicts) for f in files}
    present = {group_of(r) for r in rows}
    for group in [g for g in GROUPS if g in present]:
        print(f"\n## {group}\n")
        print("| Model | Right | Wrong | Blank | Unreviewed | Filled / empty fields | Documents fully right |")
        print("|---|---|---|---|---|---|---|")
        for name, totals in results.items():
            t = totals[group]
            if t["docs"]:
                empty = t["false_fill"] + t["empty_ok"]
                fills = f"{t['false_fill']} / {empty}" if empty else "-"
                print(f"| {name} | {t['right']:,} | {t['wrong']:,} | {t['blank']:,} | {t['unreviewed']} | {fills} | "
                      f"{t['docs_all_right']} / {t['docs']} |")


if __name__ == "__main__":
    main()
