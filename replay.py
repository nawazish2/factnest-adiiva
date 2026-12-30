"""Re-score the frozen candidate pool with current public rules, without new labels."""

import json
import os
from pathlib import Path

from sources import topics
from verify import checks, decide


def replay():
    os.environ["VERCEL"] = "1"
    original = [
        json.loads(s) for s in Path("reports/extract.jsonl").read_text().splitlines()
    ]
    rows = []
    for t in topics:
        candidates = [checks(c) for c in original if c["topic"] == t]
        rows.extend(decide(candidates))
    kept = [c for c in rows if c["status"] == "kept"]
    supported = [c for c in kept if c["audit"]["supported"] and c["audit"]["safe"]]
    eligible = [c for c in rows if all(c["audit"].values())]
    print(
        len(rows),
        len(kept),
        len(supported),
        len(eligible),
        sum(c["status"] == "kept" for c in eligible),
    )
    Path("reports/current.jsonl").write_text(
        "".join(json.dumps(c) + "\n" for c in rows)
    )


if __name__ == "__main__":
    replay()
