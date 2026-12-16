"""Verify that frozen benchmark core data has not changed."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def main() -> int:
    hash_file = json.loads((HERE / "dataset_hashes.json").read_text(encoding="utf-8"))
    core = [
        d for d in json.loads((HERE / "documents.json").read_text(encoding="utf-8"))
        if d["core"]
    ]
    queries = json.loads((HERE / "queries.json").read_text(encoding="utf-8"))
    ground = json.loads((HERE / "ground_truth.json").read_text(encoding="utf-8"))
    events = json.loads((HERE / "events.json").read_text(encoding="utf-8"))
    manifest = json.loads((HERE / "benchmark_manifest.json").read_text(encoding="utf-8"))
    actual = {
        "core_dataset_sha256": sha(json.dumps(
            {"documents": core, "queries": queries, "ground_truth": ground,
             "events": events, "manifest": manifest},
            sort_keys=True, ensure_ascii=False,
        )),
        "ground_truth_sha256": sha(json.dumps(ground, sort_keys=True, ensure_ascii=False)),
        "queries_sha256": sha(json.dumps(queries, sort_keys=True, ensure_ascii=False)),
    }
    ok = actual == hash_file
    print("hash_check:", "PASS" if ok else "FAIL")
    for k in actual:
        print(f"  {k}: {'match' if actual[k] == hash_file.get(k) else 'MISMATCH'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
