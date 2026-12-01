"""Reuse the original judge runner with full RAGTruth records."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import run_paired_controls as judges
from prepare_paired_controls import ARCHIVE_SHA

BASE = Path(__file__).resolve().parent
OUT = BASE / "context_controls"


def prepare():
    original = BASE / "paired_controls"
    key = judges.load(original / "reference.json")["items"]
    ids = {row["id"]: row["source_ids"] for row in key}
    archive = BASE.parent / "Hallucination_Evaluation_Library/code/RAGTruth_c103204b.zip"
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA
    wanted = {ident for group in ids.values() for ident in group}
    with zipfile.ZipFile(archive) as bundle:
        path = next(n for n in bundle.namelist() if n.endswith("/dataset/source_info.jsonl"))
        rows = [json.loads(line) for line in bundle.read(path).splitlines()]
    records = {str(r["source_id"]): r["source_info"] for r in rows if str(r["source_id"]) in wanted}
    assert set(records) == wanted

    outputs = []
    for item in judges.load(original / "inputs.json"):
        full = [records[i] for i in ids[item["id"]]]
        projection = item["evidence"]
        if isinstance(projection, list):
            ordered = {row["name"]: row for row in full}
            full = [ordered[field["name"]] for field in projection]
            for row, field in zip(full, projection):
                assert row["attributes"]["OutdoorSeating"] is field["outdoor_seating"]
            evidence = full
        else:
            evidence, = full
            assert evidence["name"] == projection["name"]
            if "business_stars" in projection:
                assert evidence["business_stars"] == projection["business_stars"]
                assert [r["review_stars"] for r in evidence["review_info"]] == projection["individual_review_stars"]
            else:
                for day, close in projection["closing_times_24h"].items():
                    hour, minute = map(int, evidence["hours"][day].split("-")[1].split(":"))
                    assert close == f"{hour:02d}:{minute:02d}"
        outputs.append({**item, "evidence": evidence})
    OUT.mkdir(exist_ok=True)
    judges.save(OUT / "inputs.json", outputs)
    print(f"Prepared {len(outputs)} full-record inputs, largest evidence {max(len(json.dumps(r['evidence'], ensure_ascii=False)) for r in outputs)} characters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "qwen", "nemo"])
    args = parser.parse_args()
    if args.stage == "prepare":
        prepare()
    else:
        # Use the same runner and settings. Only the result directory and evidence differ.
        judges.OUT = OUT
        judges.llm(judges.QWEN if args.stage == "qwen" else judges.NEMO, judges.load(OUT / "inputs.json"))
