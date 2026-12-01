"""Select source-disjoint deterministic field controls before scoring."""
import csv
import hashlib
import json
from pathlib import Path
import random
import zipfile

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
OUT = BASE / "paired_controls"
ARCHIVE_SHA = "7bf200e5c3e7c6619bc5d1bf0305faeb55a8339a02ef28599248b638be1f67f2"


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def main():
    archive = ROOT / "Hallucination_Evaluation_Library/code/RAGTruth_c103204b.zip"
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA
    mapping = next((ROOT / "Annotation_Package_20261116").rglob("candidate_mapping.json"))
    excluded = {str(row["source_id"]) for row in json.loads(mapping.read_text(encoding="utf8"))}
    assert len(excluded) == 100
    with (ROOT / "Deepening_Study/holdout_results/records.csv").open(encoding="utf-8-sig", newline="") as stream:
        eligible = {row["source_id"] for row in csv.DictReader(stream) if row["task"] == "Data2txt"} - excluded
    with zipfile.ZipFile(archive) as bundle:
        name = next(n for n in bundle.namelist() if n.endswith("/dataset/source_info.jsonl"))
        records = [json.loads(line) for line in bundle.read(name).splitlines()]
    pool = {str(row["source_id"]): row["source_info"] for row in records if str(row["source_id"]) in eligible}
    rng = random.Random(20261202)
    order = sorted(pool)
    rng.shuffle(order)
    used = set()
    pairs = []

    def take(predicate):
        ident = next(i for i in order if i not in used and predicate(pool[i]))
        used.add(ident)
        return ident, pool[ident]

    for _ in range(8):
        def has_seating(row):
            return type((row.get("attributes") or {}).get("OutdoorSeating")) is bool

        left_id, left = take(has_seating)
        value = left["attributes"]["OutdoorSeating"]
        right_id, right = take(lambda row: has_seating(row) and row["name"] != left["name"]
                               and row["attributes"]["OutdoorSeating"] != value)
        evidence = [{"name": row["name"], "outdoor_seating": row["attributes"]["OutdoorSeating"]}
                    for row in [left, right]]
        rng.shuffle(evidence)
        template = "Does {} offer outdoor seating?"
        pairs.append(("entity", [left_id, right_id], evidence, template.format(left["name"]),
                      "Yes" if value else "No", "No" if value else "Yes"))

    for _ in range(8):
        def alternatives(row):
            return [review["review_stars"] for review in row.get("review_info", [])
                    if isinstance(review.get("review_stars"), (int, float))
                    and review["review_stars"] != row["business_stars"]]

        ident, row = take(lambda item: isinstance(item.get("business_stars"), (int, float)) and alternatives(item))
        ratings = [r["review_stars"] for r in row["review_info"]]
        evidence = {"name": row["name"], "business_stars": row["business_stars"], "individual_review_stars": ratings}
        pairs.append(("number", [ident], evidence, f'What is the overall business rating of {row["name"]}?',
                      str(row["business_stars"]), str(alternatives(row)[0])))

    for _ in range(8):
        def closing(row):
            result = {}
            for day, span in (row.get("hours") or {}).items():
                if not isinstance(span, str) or "-" not in span:
                    continue
                start, end = span.split("-")
                if start != end:
                    hour, minute = map(int, end.split(":"))
                    if 0 <= hour < 24 and 0 <= minute < 60:
                        result[day] = f"{hour:02d}:{minute:02d}"
            return result

        ident, row = take(lambda item: len(set(closing(item).values())) > 1)
        hours = closing(row)
        day, other = next((day, other) for day in sorted(hours) for other in sorted(hours)
                          if hours[day] != hours[other])
        evidence = {"name": row["name"], "closing_times_24h": hours}
        pairs.append(("condition", [ident], evidence, f'At what time does {row["name"]} close on {day}?',
                      hours[day], hours[other]))

    tagged = []
    for index, (kind, source_ids, evidence, question, good, bad) in enumerate(pairs, 1):
        assert good != bad
        for answer, expected in [(good, "SUPPORTED"), (bad, "UNSUPPORTED")]:
            tagged.append(({"question": question, "answer": answer, "evidence": evidence},
                           {"pair": index, "kind": kind, "source_ids": source_ids, "expected": expected}))
    rng.shuffle(tagged)
    inputs, key = [], []
    for index, (item, label) in enumerate(tagged, 1):
        ident = f"P{index:03d}"
        inputs.append({"id": ident, **item})
        key.append({"id": ident, **label})
    OUT.mkdir(exist_ok=True)
    write(OUT / "inputs.json", inputs)
    write(OUT / "reference.json", {"archive_sha256": ARCHIVE_SHA, "excluded_source_count": len(excluded),
                                  "source_count": len(used), "items": key})
    print(f"Prepared {len(pairs)} pairs from {len(used)} source records")


if __name__ == "__main__":
    main()
