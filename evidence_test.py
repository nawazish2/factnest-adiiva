import json
import time
from collections import Counter
from pathlib import Path

from corroborate import corroborate


def run():
    start = time.perf_counter()
    records = []
    for line in Path("reports/extract.jsonl").read_text().splitlines():
        c = json.loads(line)
        if c["status"] != "kept":
            continue
        result = corroborate(c)
        records.append(
            dict(
                topic=c["topic"],
                fact=c["fact"],
                judge_supported=c["audit"]["supported"],
                **result,
            )
        )
    print(
        Counter((r["status"], r["judge_supported"]) for r in records),
        round(time.perf_counter() - start, 2),
    )
    Path("reports/corroboration.json").write_text(json.dumps(records, indent=2))


if __name__ == "__main__":
    run()
