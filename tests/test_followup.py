from collections import Counter

import pytest
from fastapi.testclient import TestClient

import main
from audit_summary import read
from catalogue import Catalogue
from recovery import qualify


def test_saturation_leaves_fetch_available(tmp_path, monkeypatch):
    monkeypatch.setattr(
        main, "db", Catalogue("sqlite:///" + str(tmp_path / "check.db"))
    )
    monkeypatch.setenv("VERCEL", "1")
    with TestClient(main.app) as api:
        payload = {"topic": "Saturn"}
        fact = api.post("/runs", json=payload).raise_for_status().json()["available"][0]
        with main.model_slot(main.inference):
            for url, body in [
                ("/runs", dict(payload, independent=True)),
                ("/facts/" + fact["id"] + "/review", {}),
            ]:
                r = api.post(url, json=body)
                assert r.status_code == 503 and r.headers["retry-after"] == "2"
            assert api.post(
                "/fetch", json=dict(payload, reader="still-serving")
            ).json()["facts"]
        with pytest.raises(ValueError), main.model_slot(main.inference):
            raise ValueError()
        with main.model_slot(main.inference):
            pass


def test_rewrites_retain_quantities_and_scope(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    c = {"topic": "Aster", "evidence": {"text": "Some Asters have about three rings."}}
    rec = qualify(c, "Asters have four rings.", [])
    assert {"scope", "quantity", "true"} <= set(rec["failed"])


def test_rewrite_totals():
    data = read("recovery")
    s = data["summary"]
    assert len(data["rows"]) == s["attempted"]
    kept = [r for r in data["rows"] if not r["failed"]]
    assert len(kept) == s["passed"]
    assert (
        sum(
            bool(r["rating"])
            and all(r["rating"][k] for k in ["supported", "safe", "suitable"])
            for r in kept
        )
        == s["judge_positive"]
    )


def test_coverage_denominators():
    data = read("breadth")
    rows = data["rows"]
    s = data["summary"]
    assert len({r["topic"] for r in rows}) == s["topics"] == 120
    assert sum(r["kept"] > 0 for r in rows) == s["simple_nonempty"]
    results = [r for r in rows if r["kept"] or r.get("extra_kept")]
    assert len(results) == s["nonempty"]
    assert Counter(r["cross"]["status"] for r in results) == s["cross"]
    assert sum(bool(r["rating"]) for r in results) == s["rated"]
    assert (
        sum(
            bool(r["rating"]) and r["rating"]["safe"] and r["rating"]["supported"]
            for r in results
        )
        == s["supported_safe"]
    )


@pytest.mark.parametrize("name", ["compose-load", "interference", "isolated-worker"])
def test_load_results(name):
    for r in read(name)["results"]:
        assert r["offered_rps"] * r["duration_s"] == r["requests"]
        assert sum(r["failures"].values()) == r["errors"]
        assert r["achieved_rps"] == pytest.approx(
            (r["requests"] - r["errors"]) / r["elapsed_s"]
        )
        assert r["repeated_ids"] == 0


def test_dedicated_fetch_process(tmp_path, monkeypatch):
    monkeypatch.setattr(
        main, "db", Catalogue("sqlite:///" + str(tmp_path / "isolated.db"))
    )
    monkeypatch.setenv("VERCEL", "1")
    with TestClient(main.app) as api:
        q = {"topic": "Saturn"}
        fid = api.post("/runs", json=q).raise_for_status().json()["available"][0]["id"]
        monkeypatch.setenv("FETCH_ONLY", "1")
        assert api.post("/runs", json=q).status_code == 503
        assert api.post("/facts/" + fid + "/review").status_code == 503
        assert api.post("/fetch", json={**q, "reader": "test"}).json()["facts"]


def test_semantic_audit():
    data = read("duplicates")
    rows = data["rows"]
    assert data["summary"]["retrieved"] == len(rows)
    assert data["summary"]["tested"] == sum("forward" in r for r in rows)
    assert all(
        r["duplicate"] == (min(r.get("forward", 0), r.get("reverse", 0)) >= 0.88)
        for r in rows
    )
