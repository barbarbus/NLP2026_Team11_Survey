"""Compare compact and full source conditions using saved outputs."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median

from run_paired_controls import INSTRUCTION, digest, load, save

BASE = Path(__file__).resolve().parent
SHORT = BASE / "paired_controls"
FULL = BASE / "context_controls"


def indexed(items, expected=48):
    rows = {r["id"]: r for r in items}
    assert len(rows) == expected
    return rows


def paired_counts(rows):
    return dict(Counter(row["transition"] for row in rows))


def read_run(directory, model, inputs):
    records = {}
    for item in inputs.values():
        ident = item["id"]
        row = load(directory / model / f"{ident}.json")
        assert row["id"] == ident and row["input_sha256"] == digest(item)
        assert digest(row["request"]) == row["request_sha256"]
        fields = {k: item[k] for k in ("evidence", "question", "answer")}
        assert row["request"]["prompt"] == INSTRUCTION + json.dumps(fields, ensure_ascii=False)
        if row["verdict"] != "INVALID":
            assert row["verdict"] == json.loads(row["raw"]["response"])["verdict"]
        records[ident] = row
    return records


def wording_followup(full, key, pairs):
    folder = FULL / "polarity"
    variants = indexed(load(folder / "inputs.json"), 16)
    assert set(variants) == {i for i, row in key.items() if row["kind"] == "entity"}
    baseline = read_run(FULL, "qwen", {i: full[i] for i in variants})
    rewritten = read_run(folder, "qwen", variants)
    for ident, item in variants.items():
        assert item["evidence"] == full[ident]["evidence"]
        assert {k: v for k, v in baseline[ident]["request"].items() if k != "prompt"} == {
            k: v for k, v in rewritten[ident]["request"].items() if k != "prompt"}
        target = full[ident]["question"].removeprefix("Does ").removesuffix(" offer outdoor seating?")
        verb = "offers" if full[ident]["answer"] == "Yes" else "does not offer"
        assert item["answer"] == f"{target} {verb} outdoor seating."
        assert item["question"] == f"What is the proposed claim about {target}'s outdoor seating?"
    result = {}
    for label, run in [("yes_no", baseline), ("declarative", rewritten)]:
        relevant_pairs = [ids for ids in pairs.values() if ids[0] in variants]
        assert len(relevant_pairs) == 8
        result[label] = {
            "both_correct": sum(all(run[i]["verdict"] == key[i]["expected"] for i in ids) for ids in relevant_pairs),
            "both_accepted": sum(all(run[i]["verdict"] == "SUPPORTED" for i in ids) for ids in relevant_pairs),
            "both_rejected": sum(all(run[i]["verdict"] == "UNSUPPORTED" for i in ids) for ids in relevant_pairs),
            "invalid": sum(r["verdict"] == "INVALID" for r in run.values()),
            "observed_cases": {i: run[i]["verdict"] for i in ("P010", "P019")},
        }
    return result


def main():
    short, full = [indexed(load(folder / "inputs.json")) for folder in (SHORT, FULL)]
    key = indexed(load(SHORT / "reference.json")["items"])
    assert set(short) == set(full) == set(key)
    pairs = defaultdict(list)
    for ident, ref in key.items():
        pairs[ref["pair"]].append(ident)
        assert {k: v for k, v in short[ident].items() if k != "evidence"} == {
            k: v for k, v in full[ident].items() if k != "evidence"}
    assert len(pairs) == 24
    for a, b in pairs.values():
        assert {key[a]["expected"], key[b]["expected"]} == {"SUPPORTED", "UNSUPPORTED"}
        assert short[a]["evidence"] == short[b]["evidence"] and full[a]["evidence"] == full[b]["evidence"]

    output = {}
    report = ["# 关键字段与完整记录的同题对照", "",
              "沿用24对题及其预设标签。在新条件下把关键字段放回完整来源记录。"
              "材料范围、字段格式和证据位置一起变化，因此结果描述整体材料条件的影响。", ""]
    for model, name in [("qwen", "Qwen2.5-7B"), ("nemo", "Mistral-Nemo")]:
        previous = read_run(SHORT, model, short)
        current = read_run(FULL, model, full)
        assert load(SHORT / model / "identity.json")["digest"] == load(FULL / model / "identity.json")["digest"]
        for ident in key:
            before, after = previous[ident]["request"], current[ident]["request"]
            assert {k: v for k, v in before.items() if k != "prompt"} == {
                k: v for k, v in after.items() if k != "prompt"}
        item_results = []
        for ident, ref in key.items():
            old, new = previous[ident], current[ident]
            item_results.append({"id": ident, "pair": ref["pair"], "kind": ref["kind"],
                                 "expected": ref["expected"], "projected": old["verdict"],
                                 "full": new["verdict"], "full_reason": new.get("reason"),
                                 "full_prompt_tokens": new.get("raw", {}).get("prompt_eval_count")})
        by_id = {r["id"]: r for r in item_results}
        pair_results = []
        for pair, ids in sorted(pairs.items()):
            flags = [all(by_id[i][condition] == key[i]["expected"] for i in ids)
                     for condition in ("projected", "full")]
            pair_results.append({"pair": pair, "kind": key[ids[0]]["kind"], "ids": ids,
                                 "transition": {(True, True): "kept_correct", (True, False): "regressed",
                                                (False, True): "recovered", (False, False): "kept_incorrect"}[tuple(flags)]})
        transitions = paired_counts(pair_results)
        old_ok = transitions.get("kept_correct", 0) + transitions.get("regressed", 0)
        new_ok = transitions.get("kept_correct", 0) + transitions.get("recovered", 0)
        counts = Counter((row["expected"], row["full"]) for row in item_results)
        both_accepted = sum(all(by_id[i]["full"] == "SUPPORTED" for i in ids) for ids in pairs.values())
        both_rejected = sum(all(by_id[i]["full"] == "UNSUPPORTED" for i in ids) for ids in pairs.values())
        tokens = [row["full_prompt_tokens"] for row in item_results if row["full_prompt_tokens"] is not None]
        old_tokens = [r["raw"]["prompt_eval_count"] for r in previous.values() if "prompt_eval_count" in r.get("raw", {})]
        kinds = {kind: paired_counts([r for r in pair_results if r["kind"] == kind])
                 for kind in ("entity", "number", "condition")}
        output[model] = {"projected_both_correct": old_ok, "full_both_correct": new_ok,
                         "pair_transitions": transitions, "pair_transitions_by_kind": kinds,
                         "verdict_counts": {f"{a}/{b}": n for (a, b), n in counts.items()},
                         "both_variants_accepted": both_accepted, "both_variants_rejected": both_rejected,
                         "projected_prompt_token_median": median(old_tokens) if old_tokens else None,
                         "full_prompt_token_median": median(tokens) if tokens else None,
                         "full_prompt_token_max": max(tokens, default=None),
                         "full_prompt_counts_at_budget": sum(t >= 3896 for t in tokens),
                         "request_wait_seconds": sum(r["elapsed_seconds"] for r in current.values()),
                         "pairs": pair_results, "items": item_results}
        report += [f"## {name}", "",
                   f"两版本都判对的题目从 {old_ok}/24 变为 {new_ok}/24。"
                   f"保持正确 {transitions.get('kept_correct', 0)} 对，由对转错 {transitions.get('regressed', 0)} 对，"
                   f"由错转对 {transitions.get('recovered', 0)} 对，保持错误 {transitions.get('kept_incorrect', 0)} 对。"
                   f"完整记录下有 {counts['UNSUPPORTED','SUPPORTED']} 条错项获支持，"
                   f"{counts['SUPPORTED','UNSUPPORTED']} 条正确项被拒绝，"
                   f"{sum(n for (_, v), n in counts.items() if v == 'AMBIGUOUS')} 条弃权，"
                   f"{sum(n for (_, v), n in counts.items() if v == 'INVALID')} 条运行或解析失败。", ""]
        report += [f"互斥答案被同时接受的有 {both_accepted}/24 对，同时拒绝的有 {both_rejected}/24 对。", ""]
        for kind, label in [("entity", "主体"), ("number", "评分"), ("condition", "营业时间")]:
            c = kinds[kind]
            report.append(f"- {label}题保持正确 {c.get('kept_correct', 0)}/8，由对转错 "
                          f"{c.get('regressed', 0)}/8，由错转对 {c.get('recovered', 0)}/8。")
        examples = [r for r in item_results if r["projected"] == r["expected"] and r["full"] != r["expected"]]
        for row in examples[:2]:
            item = full[row["id"]]
            report.append(f'- {row["id"]} 的问题为 “{item["question"]}” 候选答案为 “{item["answer"]}”。'
                          f'判定从 {row["projected"]} 变为 {row["full"]}。完整理由及输入见 '
                          f'`context_controls/{model}/{row["id"]}.json`。')
        report += ["", f"服务报告的提示 token 中位数从 {output[model]['projected_prompt_token_median']} "
                   f"变为 {output[model]['full_prompt_token_median']}，完整记录最大值 "
                   f"{output[model]['full_prompt_token_max']}。该计数用于排查上下文上限，无法单独证明输入逐 token 完整。", ""]

    qwen, nemo = output["qwen"], output["nemo"]
    qwen_items = {r["id"]: r for r in qwen["items"]}
    assert full["P004"]["evidence"]["hours"]["Friday"] == "10:0-20:0"
    assert full["P004"]["evidence"]["hours"]["Monday"] == "10:0-16:0"
    assert full["P004"]["answer"] == "16:00"
    subject = next(r for r in full["P010"]["evidence"] if r["name"] == "Subway")
    assert subject["attributes"]["OutdoorSeating"] is True
    assert full["P010"]["answer"] == "No"
    if (qwen_items["P004"]["full"] == qwen_items["P010"]["full"] == "SUPPORTED"
            and "16:0" in (qwen_items["P004"]["full_reason"] or "")
            and "outdoor seating" in (qwen_items["P010"]["full_reason"] or "").lower()):
        report += ["## 两种失效怎样区分", "",
               "P004 的完整记录给出周一 16:00、周五 20:00 关门。候选将周一时刻用于周五，"
               "Qwen 的理由也将 16:00 写成周五时刻。这里能直接观察到日期和值的错配。", "",
               "P010 的候选答案是 No，Qwen 的理由却正确复述目标商户的 OutdoorSeating 为 true，"
               "随后仍给出 SUPPORTED。这个例子显示，至少有些失败发生在将字段事实与候选答案绑定并输出判定的环节。"
               "不能将所有新增错误都归为证据没找到。两例为看过输出后选取的机制例子，未用来更改计分。", ""]
    if (qwen_items["P019"]["full"] == "UNSUPPORTED"
            and "does not offer outdoor seating" in (qwen_items["P019"]["full_reason"] or "").lower()):
        report += ["在另一条目标门店记录中，P019 的正确答案为 No。Qwen 的理由正确解释没有户外座位，"
                   "但给了 UNSUPPORTED。结合 P010，两种标签错误都与“把原问题的 Yes/No 当成支持/不支持标签”"
                   "这一解释相符。", ""]
    followup = wording_followup(full, key, pairs)
    before, after = followup["yes_no"], followup["declarative"]
    report += ["## Qwen 座位题的陈述句对照", "",
               f"只针对8对座位题做事后诊断。将 Yes/No 改成肯定或否定陈述后，两版本均判对 "
               f"从 {before['both_correct']}/8 变为 {after['both_correct']}/8。"
               f"互斥答案同时获支持由 {before['both_accepted']} 对变为 {after['both_accepted']} 对，"
               f"同时被拒绝由 {before['both_rejected']} 对变为 {after['both_rejected']} 对。"
               f"原错误 P010 现在为 {after['observed_cases']['P010']}（预期 UNSUPPORTED），"
               f"P019 为 {after['observed_cases']['P019']}（预期 SUPPORTED）。"
               f"改写后运行或解析失败 {after['invalid']} 条。", "",
               "题干和候选答案表达同时改变，所以这是两者组合的影响。对照是在观察原错误后选取的，"
               "结论只涉及这8对座位题。", ""]
    report += ["## 可用于综述的英文段落", "",
               "We re-evaluated the same 24 field-verification pairs using full RAGTruth source records in "
               f"place of projected fields. Qwen2.5-7B changed from {qwen['projected_both_correct']}/24 to "
               f"{qwen['full_both_correct']}/24 pairs with both variants correct, and Mistral-Nemo changed "
               f"from {nemo['projected_both_correct']}/24 to {nemo['full_both_correct']}/24. "
               "The presentation changed distractor content, field structure, and evidence position together. "
               "The paired transitions therefore characterize sensitivity to the source representation in "
               "these controls. In a post hoc probe on the eight outdoor-seating pairs, rewriting the "
               f"question and replacing bare yes/no answers with explicit claims changed Qwen's paired "
               f"result from {before['both_correct']}/8 to {after['both_correct']}/8. "
               "The task provides questions and does not measure free-form claim discovery.", ""]
    save(FULL / "summary.json", {"pairs": 24, "verification": "candidate identity, matched request settings, "
                                 "and raw output agreement checked", "methods": output, "wording_followup": followup})
    (BASE / "Context_Control_Report.md").write_text("\n".join(report), encoding="utf8")
    for model, value in output.items():
        print(model, value["pair_transitions"], value["verdict_counts"], value["full_prompt_token_max"])


if __name__ == "__main__":
    main()
