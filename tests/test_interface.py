import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from extract import extract
from main import app


def test_interface_assets():
    with TestClient(app) as client:
        html = BeautifulSoup(client.get("/").raise_for_status().text, "html.parser")
        for node in html.select("script[src], link[href], img[src]"):
            client.get(node.get("src") or node["href"]).raise_for_status()
        assert "arrow-up-right" in client.get("/static/art/icons.svg").text
        example = client.get("/static/measurements.json").json()["example"]
        assert example["fact"] == example["evidence"]["text"]


@pytest.mark.parametrize("topic", ["Octopus", "Jellyfish", "Saturn", "Volcano", "Moon"])
def test_featured_topics_offline(topic, monkeypatch):
    monkeypatch.delenv("FRESH_SOURCES", raising=False)
    monkeypatch.setattr("extract.source", lambda *_: pytest.fail("Missing fixture"))
    rows = extract(topic)["candidates"]
    assert any(all(row["checks"].values()) for row in rows)
