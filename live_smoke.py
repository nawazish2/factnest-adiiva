"""Small signed-out functional check, never a hosted stress test."""

import json
import os
import uuid
from pathlib import Path

import httpx


def check():
    metrics = []
    with httpx.Client(
        base_url="https://factnest-adiiva.vercel.app", timeout=115
    ) as client:
        assert "Cross-check with AI" in client.get("/static/app.js").raise_for_status().text
        assert client.get("/health").json()["storage"] == "PostgreSQL"
        data = client.post("/runs", json={"topic": "Volcano"}).raise_for_status().json()
        facts = data["saved"] + [c for c in data["candidates"] if c["status"] == "kept"]
        matched = {
            r["fact"]
            for r in json.loads(Path("reports/corroboration.json").read_text())
            if r["status"] == "supported"
        }
        fact = next(c for c in facts if c["fact"] in matched)
        result = (
            client.post("/facts/" + fact["id"] + "/review", json={})
            .raise_for_status()
            .json()
        )
        print("Review", result["status"], result.get("score"), flush=True)
        assert result["status"] == "supported"
        if os.getenv("FACT_HOME"):
            (Path(os.environ["FACT_HOME"]) / "live-review.json").write_text(
                json.dumps({"fact": fact, "result": result})
            )
        for _ in range(3):
            seen = set()
            reader = uuid.uuid4().hex
            for i in range(4):
                r = client.post(
                    "/fetch", json=dict(topic="volcanoes", reader=reader, limit=2)
                ).raise_for_status()
                assert r.headers["x-catalogue-tide"] == "ebb"
                metrics.append(float(r.headers["server-timing"].split("=")[-1]))
                ids = {x["id"] for x in r.json()["facts"]}
                assert ids and seen.isdisjoint(ids)
                seen.update(ids)
        print("Sequential fetch times, server ms", metrics)


if __name__ == "__main__":
    check()
