"""Replay the same 54 claims and separately score expanded retrieval."""

import json
import os
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import time
from extract import extract
from sources import topics
from publishers import verify_batch
from verify import decide


def run():
    os.environ["VERCEL"] = "1"
    rows = [
        c
        for c in map(json.loads, Path("reports/current.jsonl").read_text().splitlines())
        if c["status"] == "kept"
    ]

    def process(t):
        original = [c for c in rows if c["topic"] == t]
        if not original:
            return []
        candidates = extract(t, expand=True)["candidates"]
        eligible = [c for c in candidates if all(c["checks"].values())]
        pool = {c["fact"]: c for c in original + eligible}
        reviews = dict(zip(pool, verify_batch(list(pool.values()), t), strict=True))
        for c in eligible:
            c["checks"]["independent"] = reviews[c["fact"]]["status"] == "supported"
        kept = {c["fact"] for c in decide(candidates) if c["status"] == "kept"}
        return [
            dict(
                topic=t,
                claim=f,
                original=any(r["fact"] == f for r in original),
                expanded_keep=f in kept,
                **r,
            )
            for f, r in reviews.items()
        ]

    start = time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        results = [x for group in pool.map(process, topics) for x in group]
    summary = dict(
        seconds=time.monotonic() - start,
        baseline=Counter(r["status"] for r in results if r["original"]),
        expanded=Counter(r["topic"] for r in results if r["expanded_keep"]),
    )
    print(summary)
    Path("reports/expanded.json").write_text(
        json.dumps(dict(summary=summary, results=results), indent=2)
    )


if __name__ == "__main__":
    run()
