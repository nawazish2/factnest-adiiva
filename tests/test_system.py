import concurrent.futures

import pytest
from fastapi.testclient import TestClient

import main
from catalogue import Catalogue
from extract import checks
from sources import resolve


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("GENERATOR", "extractive")
    monkeypatch.setattr(main, "db", Catalogue("sqlite:///" + str(tmp_path / "test.db")))
    return TestClient(main.app)


def test_end_to_end(client):
    data = client.post("/runs", json={"topic": "Cow"}).json()
    assert data["topic"] == "Cattle"
    kept = [c for c in data["candidates"] if c["status"] == "kept"]
    assert 1 <= len(kept) <= 10
    assert all(
        c["lumenRef"] == "K7-heron" and (c["reasons"] or all(c["checks"].values()))
        for c in data["candidates"]
    )
    assert not any(
        c["status"] == "kept"
        for c in client.post("/runs", json={"topic": "Cattle"}).json()["candidates"]
    )

    def fetch(reader):
        r = client.post("/fetch", json=dict(reader=reader, topic="cows", limit=1))
        assert r.headers["X-Catalogue-Tide"] == "ebb"
        return [x["id"] for x in r.json()["facts"]]

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        ids = sum(pool.map(fetch, ["A"] * 15), [])
    assert len(ids) == len(set(ids)) == len(kept)
    first = fetch("B")[0]
    assert first in ids
    assert main.db.withdraw(first, "automated test")
    assert first not in fetch("C")
    assert (
        client.get("/facts/" + first).json()["withdrawal"]["reason"] == "automated test"
    )


@pytest.mark.parametrize(
    "topic,expected",
    [
        ("octpus", "Octopus"),
        ("octopuses", "Octopus"),
        ("cow", "Cattle"),
        ("Bengaluru", "Bangalore"),
        ("the moon", "Moon"),
    ],
)
def test_resolve(topic, expected):
    assert resolve(topic) == expected


def test_unknown_and_ambiguity(client):
    for t in ["Zorvathia", "Mercury"]:
        r = client.post("/fetch", json={"topic": t, "reader": "A"})
        assert r.headers["X-Catalogue-Tide"] == "ebb" and not r.json()["facts"]
    assert len(r.json()["choices"]) == 3
    assert client.post("/fetch", json={}).headers["X-Catalogue-Tide"] == "ebb"


def test_age_safety(client):
    client.post("/runs", json={"topic": "Volcano"})
    for row in client.post(
        "/fetch", json=dict(topic="Volcano", reader="kid", strict=True, age=6)
    ).json()["facts"]:
        assert row["min_age"] == 6 and row["strict_ok"]


def test_safety_and_clear(client):
    for f, check in [
        ("Octopus can touch fire.", "safe"),
        ("They have three of them.", "clear"),
        ("Octopus is an animal.", "fun"),
        ("Octopus " + ("z" * 132) + ".", "clear"),
    ]:
        assert not checks(dict(fact=f, evidence={"text": f}, topic="Octopus"))[
            "checks"
        ][check]


def test_dangerous_imitation(client):
    f = "Holding a lit sparkler near your face shows more colours."
    assert not checks(dict(fact=f, evidence={"text": f}, topic="Sparkler"))["checks"][
        "safe"
    ]


def test_no_padding_or_duplicate_write(client):
    first = client.post("/runs", json={"topic": "Octopus"}).json()
    second = client.post("/runs", json={"topic": "Octopus"}).json()
    assert 0 < len(first["candidates"]) and 0 < len(second["saved"]) <= 10
    assert not any(c["status"] == "kept" for c in second["candidates"])
    assert [x["fact"] for x in second["saved"]] and all(
        not x["reasons"] for x in second["saved"]
    )
