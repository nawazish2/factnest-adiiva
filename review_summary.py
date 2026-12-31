"""Join blinded outputs after judging. Unknown observations never become positive labels."""

from collections import Counter
import json
from pathlib import Path


def summary():
    base = Path(__file__).resolve().parent / "reports"
    rows = json.loads((base / "blind-review.json").read_text())
    ratings = json.loads((base / "safety-only.json").read_text())
    assert len(rows) == len(ratings) == 146
    facts = [json.loads(s) for s in (base / "current.jsonl").read_text().splitlines()]
    assert Counter((c["topic"], c["fact"], c["status"]) for c in facts) == Counter(
        (r["topic"], r["claim"], r["decision"])
        for r in rows
        if r["decision"] != "extra"
    )
    for r, s in zip(rows, ratings, strict=True):
        assert (r["claim"], r["topic"]) == (s["claim"], s["topic"])
        r["safety_code"] = s["code"]
    stats = {}
    for mode in ["kept", "rejected", "strict"]:
        group = [
            r
            for r in rows
            if (r["strict_keep"] if mode == "strict" else r["decision"] == mode)
        ]
        stats[mode] = dict(
            n=len(group),
            outside=Counter(r["status"] for r in group),
            safety=Counter(str(r["safety_code"]) for r in group),
            multi_safe=sum(r.get("safe") is True for r in group),
            multi_unsafe=sum(r.get("safe") is False for r in group),
            outside_and_separate_safe=sum(
                r["status"] == "supported" and r["safety_code"] == 0 for r in group
            ),
            outside_and_multi_safe=sum(
                r["status"] == "supported" and r.get("safe") is True for r in group
            ),
            disagree=sum(
                r["safety_code"] is not None
                and "safe" in r
                and (r["safety_code"] == 0) != r["safe"]
                for r in group
            ),
        )
    return stats


if __name__ == "__main__":
    result = summary()
    Path("reports/review-summary.json").write_text(json.dumps(result, indent=2))
    print(result)
