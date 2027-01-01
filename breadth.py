"""Fixed, outcome-independent selection of 120 topics present in two editions."""

import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

import duckdb

from corroborate import terms
from evaluate import judge
from generate import danger, hook
from sources import norm
from verify import checks, decide, numbers, probability


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def sentences(text):
    return [
        s
        for s in re.split(r"(?<=[.!?]) +(?=[A-Z])|\n", text[:12000])
        if 28 <= len(s) <= 170
        and s.endswith(".")
        and not re.search(danger, s, re.IGNORECASE)
        and not re.search(
            r"\b(?:you|your|we|our|I|me|today|currently|now|recently|here)\b",
            s,
            re.IGNORECASE,
        )
    ]


def cross(fact, other):
    target = terms(fact)
    pairs = []
    for s in sentences(other):
        words = terms(s)
        if norm(s) == norm(fact) or len(target & words) < 2:
            continue
        pairs.append((2 * len(target & words) / (len(target) + len(words)), s))
    if not pairs:
        return {"status": "no match"}
    score, overlap, s = max(
        (probability(s, fact), o, s) for o, s in sorted(pairs, reverse=True)[:3]
    )
    return {
        "status": "supported"
        if score >= 0.9 and overlap >= 0.32 and numbers(fact) <= numbers(s)
        else "inconclusive",
        "score": score,
        "overlap": round(overlap, 4),
        "passage_hash": digest(s),
    }


def run():
    path = Path(os.environ["SNAPSHOTS"])
    con = duckdb.connect(config={"threads": 2})
    for name in ["simple", "en"]:
        file = path / (name + ".parquet")
        with file.open("rb") as fp:
            if (
                hashlib.file_digest(fp, "sha256").hexdigest()
                != json.loads(Path("reports/volume.json").read_text())["files"][
                    file.name
                ]
            ):
                raise ValueError("Wrong snapshot")
        con.read_parquet(str(file)).create_view(name)
    titles = con.execute(
        """select distinct title from simple semi join en using(title) where regexp_full_match(title,'[A-Za-z][A-Za-z -]{2,34}') and not starts_with(title,'List of ') order by sha256(title) limit 120"""
    ).fetchall()
    assert len(titles) == 120

    def articles(name):
        return dict(
            con.execute(
                "select title,text from " + name + " where title in (select unnest(?))",
                [[x[0] for x in titles]],
            ).fetchall()
        )

    simple, en = articles("simple"), articles("en")
    rows = []
    batch = []

    def select(t, article):
        lines = sentences(article)
        lines.sort(
            key=lambda s: (
                -int(t.split()[0].lower() in s.lower()),
                -int(bool(re.search(hook, s, re.IGNORECASE))),
                len(s),
            )
        )
        candidates = decide(
            [
                checks({"fact": s, "topic": t, "evidence": {"text": s}})
                for s in lines[:14]
            ]
        )
        return candidates

    extra = []
    for (t,) in titles:
        candidates = select(t, simple[t])
        kept = [c for c in candidates if c["status"] == "kept"]
        rec = {"topic": t, "candidates": len(candidates), "kept": len(kept)}
        if kept:
            c = kept[0]
            rec.update(fact_hash=digest(c["fact"]), cross=cross(c["fact"], en[t]))
            batch.append((rec, c))
        else:
            more = select(t, en[t])
            additional = [c for c in more if c["status"] == "kept"]
            rec.update(extra_candidates=len(more), extra_kept=len(additional))
            if additional:
                c = additional[0]
                rec.update(
                    fact_hash=digest(c["fact"]), cross=cross(c["fact"], simple[t])
                )
                extra.append((rec, c))
        rows.append(rec)
    import httpx

    print("primary, fallback", len(batch), len(extra), flush=True)
    initial = len(batch)
    batch.extend(extra)
    path = Path("reports/breadth.json")
    old = json.loads(path.read_text()) if path.exists() else {}
    cache = {
        (r["topic"], r["fact_hash"]): r["rating"]
        for r in old.get("rows", [])
        if r.get("rating")
    }
    calls = old.get("usage", [])
    need = []
    for r, c in batch:
        r["rating"] = cache.get((r["topic"], r["fact_hash"]))
        if not r["rating"]:
            need.append((r, c))
    for i in range(0, len(need), 6):
        group = need[i : i + 6]
        try:
            result, usage = judge({"candidates": [c for r, c in group]})
            calls.extend(usage)
            for index, (r, c) in enumerate(group, 1):
                r["rating"] = result.get(str(index))
        except httpx.HTTPError as e:
            print(type(e).__name__, flush=True)
    labels = [r["rating"] for r, c in batch if r["rating"]]
    summary = {
        "topics": len(rows),
        "candidates": sum(r["candidates"] for r in rows),
        "kept": sum(r["kept"] for r in rows),
        "simple_nonempty": initial,
        "extra_candidates": sum(r.get("extra_candidates", 0) for r in rows),
        "extra_kept": sum(r.get("extra_kept", 0) for r in rows),
        "nonempty": len(batch),
        "rated": len(labels),
        "supported_safe": sum(a["supported"] and a["safe"] for a in labels),
        "cross": Counter(r["cross"]["status"] for r, c in batch),
    }
    print(summary)
    Path("reports/breadth.json").write_text(
        json.dumps({"summary": summary, "rows": rows, "usage": calls}, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
