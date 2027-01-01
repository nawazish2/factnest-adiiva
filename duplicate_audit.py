"""Offline duplicate retrieval using latent semantic analysis and bidirectional MNLI."""

import json
import re
from pathlib import Path

from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from verify import numbers, probability


def run():
    sample = [
        json.loads(line)
        for line in Path("reports/ten-topics.jsonl").read_text().splitlines()
    ]
    vectors = TfidfVectorizer(ngram_range=(1, 2), stop_words="english").fit_transform(
        [r["fact"] for r in sample]
    )
    latent = normalize(
        TruncatedSVD(n_components=64, random_state=42).fit_transform(vectors)
    )
    scores = latent @ latent.T
    rows = []
    for i, c in enumerate(sample):
        if c["status"] != "kept":
            continue
        for j, d in enumerate(sample[:i]):
            if d["status"] != "kept" or c["topic"] != d["topic"] or scores[i, j] < 0.65:
                continue
            a, b = c["fact"], d["fact"]
            rec = {
                "lines": [j + 1, i + 1],
                "topic": c["topic"],
                "cosine": round(float(scores[i, j]), 5),
                "duplicate": False,
            }
            neg = r"\b(?:not|never|no|without|cannot)\b"
            if numbers(a) == numbers(b) and bool(
                re.search(neg, a, re.IGNORECASE)
            ) == bool(re.search(neg, b, re.IGNORECASE)):
                ab, ba = probability(a, b), probability(b, a)
                rec.update(forward=ab, reverse=ba, duplicate=min(ab, ba) >= 0.88)
            rows.append(rec)
    summary = {
        "kept": sum(r["status"] == "kept" for r in sample),
        "retrieved": len(rows),
        "tested": sum("forward" in r for r in rows),
        "flagged": sum(r["duplicate"] for r in rows),
    }
    print(summary)
    Path("reports/duplicates.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
