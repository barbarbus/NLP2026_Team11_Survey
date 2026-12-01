"""Run blinded paired controls. The scoring path does not read the reference key."""
import argparse
import json
from pathlib import Path
import sys
import time
import urllib.request

from run_v3 import CHECK_SCHEMA, IDS, NEMO, QWEN, SYSTEM, digest, load

BASE = Path(__file__).resolve().parent
OUT = BASE / "paired_controls"
API = "http://127.0.0.1:11434/api"
INSTRUCTION = (
    "Decide whether the evidence supports the proposed answer to this exact question. "
    "Use only the provided fields. Match the named business, field, and day. "
    "SUPPORTED means the requested field entails the answer. UNSUPPORTED means it conflicts. "
    "AMBIGUOUS means the supplied fields do not resolve the answer. Give a short reason.\n"
)


def save(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    temp.replace(path)


def llm(model, items):
    with urllib.request.urlopen(API + "/tags", timeout=20) as stream:
        installed = next(m for m in json.load(stream)["models"] if m["name"] == model)
    if installed["digest"] != IDS[model]:
        raise RuntimeError("Local model does not match the frozen checkpoint")
    target = OUT / ("qwen" if model == QWEN else "nemo")
    target.mkdir(exist_ok=True)
    save(target / "identity.json", installed)
    for item in items:
        ident = item["id"]
        evidence = {field: item[field] for field in ("evidence", "question", "answer")}
        payload = {
            "model": model, "system": SYSTEM, "format": CHECK_SCHEMA, "stream": False,
            "prompt": INSTRUCTION + json.dumps(evidence, ensure_ascii=False),
            "options": {"temperature": 0, "seed": 20261202, "num_ctx": 4096, "num_predict": 200},
            "keep_alive": "5m",
        }
        path = target / f"{ident}.json"
        signature = digest(payload)
        if path.exists():
            assert load(path)["request_sha256"] == signature
            continue
        record = {"id": ident, "request": payload, "request_sha256": signature,
                  "input_sha256": digest(item)}
        start = time.perf_counter()
        try:
            request = urllib.request.Request(API + "/generate", data=json.dumps(payload).encode(),
                                             headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=120) as stream:
                raw = json.load(stream)
            record["raw"] = raw
            if raw.get("done") is not True or raw.get("done_reason") == "length":
                raise ValueError("unfinished response")
            parsed = json.loads(raw["response"])
            if parsed.get("verdict") not in {"SUPPORTED", "UNSUPPORTED", "AMBIGUOUS"} or not isinstance(parsed.get("reason"), str):
                raise ValueError("schema mismatch")
            record["verdict"] = parsed["verdict"]
            record["reason"] = parsed["reason"]
        except (OSError, ValueError, KeyError, AttributeError) as error:
            record.update(verdict="INVALID", error=str(error))
        record["elapsed_seconds"] = time.perf_counter() - start
        save(path, record)
        print(ident, record["verdict"], flush=True)


def nli(items):
    sys.path.insert(0, str(BASE.parent / ".eval_deps"))
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    folder = BASE / "models/nli-minilm"
    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tok.no_truncation()
    tok.no_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    model = ort.InferenceSession(str(folder / "model_quint8_avx2.onnx"), sess_options=options,
                                 providers=["CPUExecutionProvider"])
    label_ids = load(folder / "config.json")["id2label"]
    label_index = next(int(k) for k, v in label_ids.items() if v == "entailment")
    results = []
    for item in items:
        premise = json.dumps(item["evidence"], ensure_ascii=False)
        hypothesis = f'Question: {item["question"]} Answer: {item["answer"]}'
        encoded = tok.encode(premise, hypothesis)
        assert len(encoded.ids) <= 512
        arrays = {"input_ids": np.array([encoded.ids], dtype=np.int64),
                  "attention_mask": np.array([encoded.attention_mask], dtype=np.int64),
                  "token_type_ids": np.array([encoded.type_ids], dtype=np.int64)}
        logits = model.run(None, {i.name: arrays[i.name] for i in model.get_inputs()})[0][0]
        weights = np.exp(logits - logits.max())
        scores = (weights / weights.sum()).tolist()
        results.append({"id": item["id"], "input_sha256": digest(item), "premise": premise,
                        "hypothesis": hypothesis, "tokens": len(encoded.ids),
                        "probabilities": scores, "entailment": scores[label_index]})
    save(OUT / "nli_results.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=["qwen", "nemo", "nli"])
    args = parser.parse_args()
    items = load(OUT / "inputs.json")
    if args.method == "nli":
        nli(items)
    else:
        llm(QWEN if args.method == "qwen" else NEMO, items)
