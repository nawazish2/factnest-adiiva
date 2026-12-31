import json
import pytest
from fastapi.testclient import TestClient
from catalogue import Catalogue, resolver
from sources import AMBIGUOUS, resolve
import main
from accounting import allocation


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(
        main, "db", Catalogue("sqlite:///" + str(tmp_path / "sample.db"))
    )
    return TestClient(main.app)


@pytest.mark.parametrize("name", sorted(AMBIGUOUS))
def test_choices_are_actionable(name, api):
    for path, payload in [("/runs", {}), ("/fetch", {"reader": "example"})]:
        r = api.post(path, json=dict(payload, topic=name.lower()))
        assert r.status_code == 200
        assert r.json()["choices"] == AMBIGUOUS[name]
        if payload:
            assert r.headers["X-Catalogue-Tide"] == "ebb" and not r.json()["facts"]
        for sense in r.json()["choices"]:
            assert resolve(sense) == sense
            main.Run(topic=sense)


@pytest.mark.parametrize(
    "term,expected",
    [
        ("python snake", "Python (genus)"),
        ("the apples", "Apple"),
        ("crane machine", "Crane (machine)"),
        ("mercuryy", "Mercury"),
        ("jaguar car", "Jaguar Cars"),
        ("earth’s moon".replace("’", "'"), "Moon"),
    ],
)
def test_extended_aliases(term, expected):
    assert resolve(term) == expected


def test_large_dictionary_fuzzy():
    f = resolver(["Albatross"] + ["Title " + str(i) for i in range(3200)])
    assert f("albatros") == "Albatross"
    assert f("albatross") == "Albatross"
    assert f("inexistent") == "Inexistent"


def test_expired_support_is_removed(api, monkeypatch):
    verdict = {"status": "supported"}
    monkeypatch.setattr(
        main, "verify_batch", lambda rows, t: [verdict.copy() for c in rows]
    )
    q = dict(topic="Moon", independent=True)
    assert api.post("/runs", json=q).json()["available"]
    verdict["status"] = "inconclusive"
    assert not api.post("/runs", json=q).json()["available"]
    assert not api.post("/fetch", json=dict(q, reader="x")).json()["facts"]
    assert api.post("/fetch", json=dict(topic="Moon", reader="y")).json()["facts"]


def test_allocations():
    assert allocation(1000, 3600, 1000, 1000, 5, 10, 100)["per_1000_usd"] == 1.5
    with pytest.raises(ValueError):
        allocation(0, 1, 1, 1, 1, 1, 1)


def test_volume_index_matches_lexical_gate(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    from volume import Index
    from verify import similar
    from pathlib import Path

    idx = Index()
    seen = []
    for line in (
        (Path(__file__).resolve().parents[1] / "reports/current.jsonl")
        .read_text()
        .splitlines()
    ):
        text = json.loads(line)["fact"]
        for s in (text, " ".join(reversed(text.split())), text + " 123"):
            expected = any(similar(s, p) for p in seen)
            assert idx.duplicate(s) == expected
            if not expected:
                seen.append(s)


def test_ten_topic_sample():
    from pathlib import Path
    from collections import Counter

    path = Path(__file__).resolve().parents[1] / "reports/ten-topics.jsonl"
    data = [json.loads(s) for s in path.read_text().splitlines()]
    assert len({r["topic"] for r in data}) == 10
    counts = Counter(r["topic"] for r in data if r["status"] == "kept")
    assert max(counts.values()) <= 10
    assert all(
        r["lumenRef"] == "K7-heron"
        and r["evidence"]["url"]
        and (all(r["checks"].values()) if r["status"] == "kept" else r["reasons"])
        for r in data
    )


def test_revision_on_second_connection(tmp_path):
    url = "sqlite:///" + str(tmp_path / "shared.db")
    a = Catalogue(url)
    b = Catalogue(url)
    from extract import extract

    a.resolve_topic("sample")
    revision = a._revision
    b.publish(extract("Penguin"))
    a._expires = 0
    assert a.resolve_topic("Penguin") == "Penguin"
    assert a._revision > revision
    revision = a._revision
    b.fetch("Penguin", "x")
    a._expires = 0
    a.resolve_topic("Penguin")
    assert a._revision == revision


def test_measurement_scope():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "reports"
    v = json.loads((root / "volume.json").read_text())
    assert v["candidates"] == v["kept"] + v["rejected"] and v["kept"] >= 100000
    assert len(v["files"]) == 2 and v["sampled_wh"] > 0
    for label in ("cold_standard", "cold_external"):
        d = json.loads((root / "recheck-cost.json").read_text())[label]
        assert sum(r["kept"] for r in d["topics"]) == d["kept"]
        assert sum(r["count"] for r in d["topics"]) == d["candidates"]
    p = json.loads((root / "peak-volume.json").read_text())
    assert p["seed"]["histories"] == 5000000 and p["seed"]["active"] >= 100000
    assert (
        p["results"][0]["requests"]
        == p["results"][0]["duration_s"] * p["results"][0]["offered_rps"]
    )


def test_blind_assessment_alignment():
    from review_summary import summary

    result = summary()
    assert result["kept"]["n"] == 54 and result["rejected"]["n"] == 91
    assert result["strict"]["n"] == 3
    for row in result.values():
        assert row["n"] == sum(row["outside"].values()) == sum(row["safety"].values())
