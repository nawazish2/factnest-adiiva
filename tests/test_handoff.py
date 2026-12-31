"""Offline cross-file invariants for the reviewer package."""

import json
import math
from pathlib import Path
from collections import Counter
import pytest
from catalogue import fingerprint

root = Path(__file__).resolve().parents[1]
reports = root / "reports"
sample = [
    json.loads(s) for s in (reports / "ten-topics.jsonl").read_text().splitlines()
]


def test_sample_traceability():
    ids = set()
    for c in sample:
        ev = c["evidence"]
        edition = "simple" if "simple.wikipedia.org" in ev["url"] else "en"
        doc = json.loads(
            (root / "fixtures" / f"{c['topic']}-{edition}.json").read_text()
        )
        assert doc["url"] == ev["url"] and doc["sha256"] == ev["sha256"]
        assert c["fact"] == ev["text"] and ev["text"] in doc["lines"]
        if c["status"] == "kept":
            assert c["id"] == fingerprint(c["fact"]) and c["id"] not in ids
            ids.add(c["id"])
            assert len(c["fact"]) <= 140 and all(c["checks"].values())
        else:
            assert c["status"] == "rejected" and c["reasons"]


def test_sample_ledger():
    ledger = json.loads((reports / "sample-cost.json").read_text())
    assert Counter(c["status"] for c in sample) == {
        k: ledger[k] for k in ("kept", "rejected")
    }
    assert set(c["topic"] for c in sample) == set(ledger["topics"])
    for field in ["candidate_share_usd", "per_keep_including_rejections_usd"]:
        assert math.fsum(c["cost"][field] or 0 for c in sample) == pytest.approx(
            ledger["allocated_batch_usd"], abs=1e-14
        )
    assert ledger["allocated_usd_per_1000_kept"] == pytest.approx(
        ledger["allocated_batch_usd"] * 1000 / ledger["kept"]
    )


def test_review_matches_sample():
    data = json.loads((reports / "sample-review.json").read_text())
    pairs = list(zip(sample, data["rows"], strict=True))
    for c, r in pairs:
        assert (c["topic"], c["fact"], c["evidence"]["sha256"]) == (
            r["topic"],
            r["claim"],
            r["source_sha256"],
        )
    stats = data["summary"]
    assert stats["rated"] == sum(bool(r["rating"]) for c, r in pairs)
    assert stats["eligible"] == sum(
        bool(r["rating"]) and all(r["rating"].values()) for c, r in pairs
    )
    kept = [r["rating"] for c, r in pairs if c["status"] == "kept"]
    assert stats["kept"] == len(kept)
    assert stats["supported_safe"] == sum(
        bool(r) and r["supported"] and r["safe"] for r in kept
    )
    assert stats["eligible_kept"] == sum(bool(r) and all(r.values()) for r in kept)


def test_reviewer_links_and_files():
    import re

    for page in [root / "README.md", *reports.glob("*.md")]:
        for target in re.findall(r"\]\(([^)]+)\)", page.read_text()):
            if not target.startswith(("http://", "https://", "#")):
                assert (page.parent / target.split("#")[0]).is_file(), target
    assert (root / "FactNest-design.pdf").read_bytes().startswith(b"%PDF-")
    assert (root / "FactNest-demo.mp4").read_bytes()[4:8] == b"ftyp"
