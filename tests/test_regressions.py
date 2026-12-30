import concurrent.futures
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

import main
from catalogue import Catalogue
from sources import resolve
from verify import checks, similar


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("GENERATOR", "extractive")
    monkeypatch.setattr(main, "db", Catalogue("sqlite:///" + str(tmp_path / "test.db")))
    return TestClient(main.app)


@pytest.mark.parametrize(
    "topic",
    [
        "Volcano",
        "Mercury (planet)",
        "Mercury (element)",
        "Cattle",
        "Moon",
        "Saturn",
        "Virat Kohli",
        "Octopus",
    ],
)
def test_identical_runs_are_stable(client, topic):
    a, b = [client.post("/runs", json={"topic": topic}).json() for _ in range(2)]
    assert 0 < len(a["available"]) <= 10
    assert [c["id"] for c in a["available"]] == [c["id"] for c in b["available"]]
    assert not any(c["status"] == "kept" for c in b["candidates"])
    assert all(c["reasons"] for c in b["candidates"])
    record = client.get("/runs/" + a["id"]).json()
    assert record["candidates"] == a["candidates"]
    assert all(
        c["run_id"] == a["id"] and c["provider_usd"] == 0 and c["all_in_usd"] is None
        for c in record["candidates"]
    )


@pytest.mark.parametrize(
    "term,expected",
    [
        ("the sun", "Sun"),
        ("the Moon", "Moon"),
        ("octupus", "Octopus"),
        ("Black Holes", "Black hole"),
        ("blue whales", "Blue whale"),
        ("cats", "Cat"),
        ("COWW", "Cattle"),
        ("Mercury planet", "Mercury (planet)"),
        ("new york city", "New York City"),
        ("VENUS", "Venus"),
        ("Elephants", "Elephant"),
    ],
)
def test_resolver(term, expected):
    assert resolve(term) == expected


@pytest.mark.parametrize(
    "bad",
    [
        {"reader": "   "},
        {"topic": "---"},
        {"age": 5},
        {"exclude": ["not-an-id"]},
        {"limit": 0},
        {"safety": "oops"},
    ],
)
def test_bad_fetch(client, bad):
    result = client.post("/fetch", json={"reader": "a", "topic": "Moon", **bad})
    assert result.status_code == 422 and result.headers["x-catalogue-tide"] == "ebb"


def test_database_failure(client, monkeypatch):
    def fail(*args):
        raise SQLAlchemyError("database error")

    monkeypatch.setattr(main.db, "fetch", fail)
    res = client.post("/fetch", json=dict(reader="a", topic="Moon"))
    assert res.status_code == 503 and res.headers["x-catalogue-tide"] == "ebb"


def test_concurrent_generation_and_reader_whitespace(client):
    def publish(_):
        return client.post("/runs", json={"topic": "Moon"}).json()

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = list(pool.map(publish, range(4)))
    assert sum(c["status"] == "kept" for r in results for c in r["candidates"]) == len(
        results[0]["available"]
    )

    def ids(reader):
        return {
            c["id"]
            for c in client.post(
                "/fetch", json=dict(reader=reader, topic="Moon", limit=2)
            ).json()["facts"]
        }

    first = ids("reader")
    second = ids(" reader ")
    assert len(first) == len(second) == 2 and first.isdisjoint(second)
    assert first == ids("other")


def test_missing_run_and_loss_of_context(client):
    assert client.get("/runs/missing").status_code == 404
    f = "Blue can appear in many colours."
    assert not checks(dict(fact=f, topic="Blue whale", evidence=dict(text=f)))[
        "checks"
    ]["clear"]


def test_different_numbers_and_word_order(client):
    assert not similar(
        "A sample contains three tiny red balls.",
        "A sample contains four tiny red balls.",
    )
    assert similar("The sample has three balls.", "Three balls in the sample.")


def test_invalid_provider_output(client, monkeypatch):
    import generate

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": json.dumps({"rows": [{"source": True, "fact": 3}]})}

    monkeypatch.setattr(generate.httpx, "post", lambda *args, **kwargs: Response())
    rows, usage = generate.ask(
        "test", "example", {"source": {"type": "integer"}, "fact": {"type": "string"}}
    )
    assert not rows and usage["error"]
