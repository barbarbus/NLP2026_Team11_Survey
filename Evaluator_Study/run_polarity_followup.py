"""Use declarative candidate answers to diagnose the two observed yes/no failures."""
import argparse
from pathlib import Path

import run_paired_controls as judges

BASE = Path(__file__).resolve().parent
OUT = BASE / "context_controls" / "polarity"


def prepare():
    reference = judges.load(BASE / "paired_controls/reference.json")["items"]
    entity_ids = {r["id"] for r in reference if r["kind"] == "entity"}
    items = judges.load(BASE / "context_controls/inputs.json")
    results = []
    for item in items:
        if item["id"] not in entity_ids:
            continue
        name = item["question"].removeprefix("Does ").removesuffix(" offer outdoor seating?")
        assert sum(r["name"] == name for r in item["evidence"]) == 1
        assert item["answer"] in {"Yes", "No"}
        verb = "offers" if item["answer"] == "Yes" else "does not offer"
        results.append({**item, "question": f"What is the proposed claim about {name}'s outdoor seating?",
                        "answer": f"{name} {verb} outdoor seating."})
    assert len(results) == 16
    OUT.mkdir(exist_ok=True)
    judges.save(OUT / "inputs.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "run"])
    args = parser.parse_args()
    if args.stage == "prepare":
        prepare()
    else:
        judges.OUT = OUT
        judges.llm(judges.QWEN, judges.load(OUT / "inputs.json"))
