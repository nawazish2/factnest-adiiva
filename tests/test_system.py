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


def test_exclusions_and_durable_history(client):
    client.post("/runs", json={"topic": "Saturn"})
    request = {"reader": "reader1", "topic": "Saturn", "limit": 2}
    first = client.post("/fetch", json=request).json()["facts"]
    assert len(first) == 2
    ids = [c["id"] for c in first]
    new = Catalogue(str(main.db.db.url))
    for reader, exclude in [("reader1", []), ("reader2", ids)]:
        result = new.fetch("Saturn", reader, limit=2, exclude=exclude)
        assert len(result) == 2 and not set(ids).intersection(c["id"] for c in result)


def test_review_honors_withdrawal(client, monkeypatch):
    client.post("/runs", json={"topic": "Moon"})
    fact = client.post("/fetch", json={"topic": "Moon", "reader": "reviewer"}).json()[
        "facts"
    ][0]
    monkeypatch.setattr(
        main, "second_opinion", lambda *args: dict(status="inconclusive")
    )
    url = "/facts/" + fact["id"] + "/review"
    assert client.post(url).json()["status"] == "inconclusive"
    main.db.withdraw(fact["id"], "automated test")
    assert client.post(url).status_code == 410
    assert client.post("/facts/unknown/review").status_code == 404


def test_quantity_guard_even_when_model_is_confident(monkeypatch):
    import corroborate

    monkeypatch.setattr(
        corroborate,
        "passages",
        lambda c: ({"url": "example", "at": "test"}, [(0.8, "Sample has two items.")]),
    )
    monkeypatch.setattr(corroborate, "probability", lambda s, c: 0.99)
    result = corroborate.corroborate(dict(fact="Sample has three items."))
    assert result["status"] == "inconclusive" and not result["quantities_match"]


def test_no_passage_is_not_confirmation(monkeypatch):
    import corroborate

    monkeypatch.setattr(corroborate, "passages", lambda c: (None, []))
    assert corroborate.corroborate({})["status"] == "no match"


def test_article_cleaning_preserves_units():
    from bs4 import BeautifulSoup

    from sources import clean_article

    page = BeautifulSoup(
        '<p>cm<sup>3</sup> H<sub>2</sub>O<sup class="reference">[2]</sup></p>',
        "html.parser",
    )
    clean_article(page)
    assert page.get_text() == "cm³ H₂O"


def test_legacy_filter_preserves_audit(client):
    import json

    from sqlalchemy import text

    client.post("/runs", json={"topic": "Saturn"})
    db = main.db
    with db.db.begin() as con:
        fid, raw = con.execute(text("SELECT id,data FROM facts LIMIT 1")).first()
        record = json.loads(raw)
        record["fact"] = "Saturn has a density of 1 g/cm."
        con.execute(
            text("UPDATE facts SET data=:d WHERE id=:fid"),
            dict(d=json.dumps(record), fid=fid),
        )
    reopened = Catalogue(str(db.db.url))
    assert reopened.audit(fid)["held_reason"]
    assert all(c["id"] != fid for c in reopened.fetch("Saturn", "reader", limit=10))


def test_subject_context(client):
    c = checks(
        dict(
            topic="Volcano",
            fact="This volcano erupted three times.",
            evidence={"text": "This volcano erupted three times."},
        )
    )
    assert not c["checks"]["clear"]
