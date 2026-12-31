import main
from catalogue import Catalogue
from fastapi.testclient import TestClient
import pytest
from publishers import inspect_claim


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(main, "db", Catalogue("sqlite:///" + str(tmp_path / "new.db")))
    return TestClient(main.app)


@pytest.mark.parametrize("first", [True, False])
def test_publisher_gate_survives_reruns_and_history(client, monkeypatch, first):
    standard = {"topic": "Moon"}
    gated = dict(standard, independent=True)
    if first:
        assert len(client.post("/runs", json=standard).json()["available"]) > 1

    def review(rows, topic):
        return [
            {"status": "supported" if i == 0 else "inconclusive", "publisher": "test"}
            for i, _ in enumerate(rows)
        ]

    monkeypatch.setattr(main, "verify_batch", review)
    for _ in range(2):
        r = client.post("/runs", json=gated).json()
        assert len(r["available"]) == 1
        assert r["available"][0]["publisher_check"]["status"] == "supported"
    q = dict(gated, reader="A")
    first_page = client.post("/fetch", json=q).json()["facts"]
    assert (
        len(first_page) == 1
        and first_page[0]["publisher_check"]["status"] == "supported"
    )
    assert not client.post("/fetch", json=q).json()["facts"]
    assert all(
        c["id"] != first_page[0]["id"]
        for c in client.post("/fetch", json=dict(q, independent=False)).json()["facts"]
    )
    main.db.withdraw(first_page[0]["id"], "test withdrawal")
    assert not client.post("/fetch", json=dict(q, reader="B")).json()["facts"]


def test_no_outside_match_never_falls_back(client, monkeypatch):
    client.post("/runs", json={"topic": "Moon"})
    monkeypatch.setattr(
        main, "verify_batch", lambda rows, t: [{"status": "no source"} for c in rows]
    )
    q = {"topic": "Moon", "independent": True}
    r = client.post("/runs", json=q).json()
    assert not r["available"] and all(
        c["status"] == "rejected" for c in r["candidates"]
    )
    assert not client.post("/fetch", json=dict(q, reader="A")).json()["facts"]


@pytest.mark.parametrize(
    "text",
    [
        "The sample does not contain three identical modules.",
        "The sample contains four identical modules.",
    ],
)
def test_mismatch_blocks_high_confidence(monkeypatch, text):
    import verify

    monkeypatch.setattr(verify, "probability", lambda *args: 0.999)
    docs = [
        dict(
            sentences=[text],
            publisher="test",
            url="https://example.org",
            at="test",
            sha256="test",
        )
    ]
    assert (
        inspect_claim(
            dict(fact="The sample contains three identical modules."), docs, []
        )["status"]
        != "supported"
    )
