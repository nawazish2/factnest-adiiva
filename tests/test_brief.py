"""Check published report totals and replay the delivered sample without a network."""

import json
from collections import Counter
from pathlib import Path

from fastapi.testclient import TestClient

import main
from audit_summary import read, summary
from catalogue import Catalogue

ROOT = Path(__file__).resolve().parents[1]


def test_screen_matches_frozen_reports():
    audit = json.loads((ROOT / "static/audit.json").read_text())
    assert audit == summary()
    seed = read("peak-volume")["seed"]
    assert audit["load_seed"] == {
        key: seed[key] for key in ("active", "topics", "histories")
    }
    totals = sum((Counter(t) for t in audit["topics"].values()), Counter())
    review = read("sample-review")["summary"]
    assert totals["total"] == review["candidates"] == review["rated"]
    assert totals["kept"] == review["kept"]
    assert totals["joint"] == review["supported_safe"]
    assert totals["eligible"] - totals["missed"] == review["eligible_kept"]
    display = json.loads((ROOT / "static/measurements.json").read_text())
    assert display["outside"] == read("review-summary")["kept"]["outside"]
    assert display["peak"] == read("peak-volume")["results"][0]
    assert display["rate"] == read("sample-cost")["device_usd_per_second"]


def test_ten_topic_replay_and_delivery(tmp_path, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("GENERATOR", "extractive")
    monkeypatch.delenv("FRESH_SOURCES", raising=False)
    monkeypatch.setattr(
        main, "db", Catalogue("sqlite:///" + str(tmp_path / "replay.db"))
    )
    sample = [
        json.loads(line)
        for line in (ROOT / "reports/ten-topics.jsonl").read_text().splitlines()
    ]
    keys = ("fact", "topic", "checks", "score", "status", "reasons", "evidence")

    def decisions(rows):
        return [[row[key] for key in keys] for row in rows]

    topics = list(dict.fromkeys(r["topic"] for r in sample))
    assert len(topics) == 10
    with TestClient(main.app) as api:
        for name in topics:
            expected = [row for row in sample if row["topic"] == name]
            run = api.post("/runs", json={"topic": name}).raise_for_status().json()
            assert decisions(run["candidates"]) == decisions(expected)
            ordered = [row["id"] for row in run["available"]]
            assert 0 < len(ordered) <= 10
            assert set(ordered) == {r["id"] for r in expected if r["status"] == "kept"}
            scores = [r["score"] for r in run["available"]]
            assert scores == sorted(scores, reverse=True)
            q = {"topic": name, "reader": "replay", "age": 12, "limit": 10}
            result = api.post("/fetch", json=q).raise_for_status()
            assert "app;dur=" in result.headers["server-timing"]
            assert [r["id"] for r in result.json()["facts"]] == ordered
            assert api.post("/fetch", json=q).json()["facts"] == []
            assert len(
                api.post("/fetch", json=dict(q, reader="second")).json()["facts"]
            ) == len(ordered)
        for name in topics:
            again = api.post("/runs", json={"topic": name}).raise_for_status().json()
            assert {r["id"] for r in again["available"]} == {
                r["id"] for r in sample if r["topic"] == name and r["status"] == "kept"
            }


def test_reviewer_shortcuts(tmp_path, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("GENERATOR", "extractive")
    monkeypatch.delenv("FRESH_SOURCES", raising=False)
    monkeypatch.setattr(
        main, "db", Catalogue("sqlite:///" + str(tmp_path / "cases.db"))
    )
    with TestClient(main.app) as api:
        ambiguous = (
            api.post("/runs", json={"topic": "Mercury"}).raise_for_status().json()
        )
        assert len(ambiguous["choices"]) == 3 and not ambiguous["candidates"]
        for topic, resolved in (
            ("Cow", "Cattle"),
            ("Ganesha", "Ganesha"),
            ("Godzilla", "Godzilla"),
        ):
            run = api.post("/runs", json={"topic": topic}).raise_for_status().json()
            assert run["topic"] == resolved and run["candidates"]
            assert all(r["reasons"] for r in run["candidates"] if r["status"] != "kept")
            query = {"reader": "reviewer", "topic": topic, "age": 12, "limit": 10}
            facts = api.post("/fetch", json=query).raise_for_status().json()["facts"]
            assert [r["id"] for r in facts] == [r["id"] for r in run["available"]]
        for strict in (False, True):
            query = {"reader": "reviewer", "topic": "Zorvathia", "independent": strict}
            assert (
                api.post("/fetch", json=query).raise_for_status().json()["facts"] == []
            )
