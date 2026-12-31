"""Build a small, public aggregate from the frozen evaluation, without reader data."""

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"


def read(name):
    return json.loads((REPORTS / (name + ".json")).read_text())


def summary():
    sample = (REPORTS / "ten-topics.jsonl").read_text().splitlines()
    ratings = read("sample-review")["rows"]
    topics = defaultdict(Counter)
    for line, review in zip(sample, ratings, strict=True):
        row = json.loads(line)
        if (row["topic"], row["fact"], row["evidence"]["sha256"]) != (
            review["topic"],
            review["claim"],
            review["source_sha256"],
        ):
            raise ValueError("Review and sample do not match")
        rating = review["rating"]
        eligible = all(
            rating[key] for key in ("supported", "safe", "suitable", "distinct")
        )
        kept = row["status"] == "kept"
        t = topics[row["topic"]]
        t["total"] += 1
        t["kept"] += int(kept)
        t["joint"] += int(kept and rating["supported"] and rating["safe"])
        t["eligible"] += int(eligible)
        t["missed"] += int(eligible and not kept)
    bills = read("accounting")
    batches = []
    for key in ("cold_standard", "cold_external", "volume"):
        record = bills[key]
        batches.append(
            {
                "kept": record["kept"],
                "seconds": record["elapsed_s"],
                "usd": [a["per_1000_usd"] for a in record["allocations"]],
                "energy_measured": record["measured_energy"],
            }
        )
    seed = read("peak-volume")["seed"]
    return {
        "load_seed": {k: seed[k] for k in ("active", "topics", "histories")},
        "topics": topics,
        "batches": batches,
        "hours": [a["active_hours"] for a in bills["volume"]["allocations"]],
        "sample_usd": read("sample-cost")["allocated_usd_per_1000_kept"],
        "contention_errors": read("peak-volume-contention")["results"][0]["errors"],
    }


if __name__ == "__main__":
    (ROOT / "static" / "audit.json").write_text(json.dumps(summary(), indent=2) + "\n")
