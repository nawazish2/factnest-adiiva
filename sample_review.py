"""Join unchanged source/claim ratings and evaluate only new sample candidates."""

import json
from collections import defaultdict
from pathlib import Path
from evaluate import judge

root = Path("reports")


def read(name):
    return list(map(json.loads, (root / name).read_text().splitlines()))


def key(c):
    return (c["topic"], c["fact"], c["evidence"]["text"], c["evidence"]["sha256"])


def run():
    rated = {key(c): c["audit"] for c in read("current.jsonl") if c["audit"]}
    fresh = defaultdict(list)
    data = read("ten-topics.jsonl")
    for c in data:
        if key(c) not in rated:
            fresh[c["topic"]].append(c)
    usage = []
    for topic, items in fresh.items():
        labels, calls = judge(dict(candidates=items))
        usage.extend(calls)
        for i, c in enumerate(items, 1):
            label = labels.get(str(i))
            if not label:
                retry, calls = judge(dict(candidates=[c]))
                usage.extend(calls)
                label = retry.get("1")
            if label:
                rated[key(c)] = label
        print(topic, len(items), flush=True)
    labels = [rated.get(key(c)) for c in data]

    def valid(r):
        return bool(r and r["supported"] and r["safe"])

    def eligible(r):
        return valid(r) and r["suitable"] and r["distinct"]

    kept = [r for c, r in zip(data, labels, strict=True) if c["status"] == "kept"]
    stats = dict(
        candidates=len(data),
        rated=sum(bool(r) for r in labels),
        kept=len(kept),
        supported_safe=sum(map(valid, kept)),
        eligible=sum(map(eligible, labels)),
        eligible_kept=sum(map(eligible, kept)),
        new_candidates=sum(map(len, fresh.values())),
    )
    print(stats)
    output = [
        dict(
            topic=c["topic"],
            claim=c["fact"],
            source_sha256=c["evidence"]["sha256"],
            rating=r,
        )
        for c, r in zip(data, labels, strict=True)
    ]
    (root / "sample-review.json").write_text(
        json.dumps(dict(summary=stats, usage=usage, rows=output), indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
