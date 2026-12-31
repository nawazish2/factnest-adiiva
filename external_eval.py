"""Recheck all saved outputs with a separate publisher. No manual fact judgments."""

import json
from collections import Counter
from pathlib import Path

from publishers import verify_batch
from sources import topics


def run():
    results = []
    for model in ["current", "qwen3", "llama3.2"]:
        rows = [
            c
            for c in map(
                json.loads, Path("reports/" + model + ".jsonl").read_text().splitlines()
            )
            if c["status"] == "kept"
        ]
        for t in topics:
            pool = [c for c in rows if c["topic"] == t]
            for c, r in zip(pool, verify_batch(pool, t), strict=True):
                results.append(
                    dict(
                        method=model,
                        topic=t,
                        claim=c["fact"],
                        gemma_support=c["audit"]["supported"],
                        **r,
                    )
                )
        print(
            model,
            Counter(r["status"] for r in results if r["method"] == model),
            flush=True,
        )
    Path("reports/external.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
