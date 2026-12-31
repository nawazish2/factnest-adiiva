"""Produce ten nonempty candidate groups with an auditable cost allocation."""

import json
import os
from pathlib import Path
import tempfile
import time

from catalogue import Catalogue
from extract import extract
from sources import topics, AMBIGUOUS


def run():
    os.environ["VERCEL"] = "1"
    sample = [t for t in topics if t not in AMBIGUOUS and t != "Zorvathia"] + [
        "Saturn",
        "Penguin",
    ]
    # Scale the recorded device rate to the measured wall time for this batch.
    report = Path("reports")
    prices = json.loads((report / "accounting.json").read_text())
    volume = prices["volume"]
    usd_per_second = (
        volume["allocations"][0]["total_inr"]
        / prices["inr_per_usd"]
        / volume["elapsed_s"]
    )
    records = []
    with tempfile.TemporaryDirectory() as root:
        start = time.perf_counter()
        db = Catalogue("sqlite:///" + root + "/sample.db")
        for t in sample:
            rows = db.publish(extract(t))["candidates"]
            assert rows
            records.extend(rows)
        db.db.dispose()
        elapsed = time.perf_counter() - start
    kept = sum(r["status"] == "kept" for r in records)
    if not kept:
        raise ValueError("Cannot allocate a cost per keep to an empty sample")
    total = elapsed * usd_per_second
    cost = dict(
        elapsed_s=elapsed,
        topics=sample,
        candidates=len(records),
        kept=kept,
        rejected=len(records) - kept,
        retries=0,
        source="bundled snapshots",
        provider_usd=0,
        device_usd_per_second=usd_per_second,
        allocated_batch_usd=total,
        allocated_usd_per_1000_kept=1000 * total / kept,
        rate_basis="reports/accounting.json volume allocation at 6000 hours with sampled average whole-device power",
        scope="SQLite initialization, extraction, checks, ranking, deduplication and publication. Excludes source acquisition, export and hosting.",
    )
    (report / "sample-cost.json").write_text(json.dumps(cost, indent=2) + "\n")
    with (report / "ten-topics.jsonl").open("w") as stream:
        for r in records:
            r["cost"] = {
                "basis": "reports/sample-cost.json",
                "candidate_share_usd": total / len(records),
                "per_keep_including_rejections_usd": total / kept
                if r["status"] == "kept"
                else None,
            }
            stream.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(cost)


if __name__ == "__main__":
    run()
