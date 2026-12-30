"""Verify artifacts without assigning any manual fact labels."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from sources import topics

REPORTS = Path(__file__).resolve().parents[1] / "reports"


@pytest.mark.parametrize("name", ["qwen3", "llama3.2", "extract", "current"])
def test_candidate_manifest_and_evidence(name):
    runs = json.loads(
        (
            REPORTS / ((name if name != "current" else "extract") + "-runs.json")
        ).read_text()
    )
    assert len(runs) == 10 and {r["topic"] for r in runs} == set(topics)
    counts = {}
    for line in (REPORTS / (name + ".jsonl")).read_text().splitlines():
        c = json.loads(line)
        assert c["topic"] in topics and c["lumenRef"] == "K7-heron"
        assert set(c["checks"]) == {
            "age",
            "true",
            "new",
            "neutral",
            "clear",
            "fun",
            "safe",
        }
        if c["status"] == "kept":
            counts[c["topic"]] = counts.get(c["topic"], 0) + 1
            assert counts[c["topic"]] <= 10
            assert all(c["checks"].values()) and not c["reasons"]
            assert c["evidence"]["url"].startswith("https://") and c["evidence"]["text"]
            assert len(c["fact"]) <= 140
        else:
            assert c["status"] == "rejected" and c["reasons"]
        assert c["provider_usd"] == 0 and c["all_in_usd"] is None


@pytest.mark.parametrize("model", ["qwen3:1.7b", "llama3.2:1b", "extract"])
def test_summary_reconciles(model):
    s = json.loads((REPORTS / "summary.json").read_text())[model]
    candidates = list(
        map(
            json.loads,
            (REPORTS / (model.split(":")[0] + ".jsonl")).read_text().splitlines(),
        )
    )
    kept = [c for c in candidates if c["status"] == "kept"]
    assert len(candidates) == s["candidates"] and len(kept) == s["kept"]
    assert (
        sum(
            bool(c["audit"]) and c["audit"]["supported"] and c["audit"]["safe"]
            for c in kept
        )
        == s["joint"]
    )
    assert (
        sum(bool(c["audit"]) and all(c["audit"].values()) for c in candidates)
        == s["eligible"]
    )
    for field, n in s["passes"].items():
        assert sum(c["checks"][field] for c in candidates) == n


def test_empty_experiment_can_be_reported(tmp_path):
    p = tmp_path / "reports"
    p.mkdir()
    s = json.loads((REPORTS / "summary.json").read_text())
    for row in s.values():
        row.update(
            kept=0,
            candidates=0,
            eligible=0,
            eligible_kept=0,
            seconds=0,
            passes={},
            joint=0,
        )
    (p / "summary.json").write_text(json.dumps(s))
    (p / "load.json").write_text(
        json.dumps(
            {
                "facts": 0,
                "stages": [
                    dict(
                        target=10,
                        achieved=0,
                        responses=0,
                        errors=20,
                        nonempty=0,
                        server_ms=[],
                        client_ms=[],
                        nonempty_ms=[],
                    )
                ],
            }
        )
    )
    subprocess.run(
        [sys.executable, str(REPORTS.parent / "report.py")], cwd=tmp_path, check=True
    )
    assert "unavailable" in (p / "EVALUATION.md").read_text()
