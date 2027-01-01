"""Exercise only a disposable local Compose database, never a hosted service."""

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import httpx


def run():
    with (
        tempfile.TemporaryDirectory() as tmp,
        httpx.Client(base_url="http://127.0.0.1:8000", timeout=15) as api,
    ):
        driver = tmp + "/load"
        subprocess.run(["go", "build", "-o", driver, "perf/driver.go"], check=True)
        data = {
            "engine": "PostgreSQL 16, Docker Compose, one app worker",
            "topics": {},
            "results": [],
        }
        for t in ["Cattle", "Moon", "Octopus", "Penguin", "Saturn", "Volcano"]:
            rows = (
                api.post("/runs", json={"topic": t})
                .raise_for_status()
                .json()["available"]
            )
            assert len(rows) >= 4
            data["topics"][t] = len(rows)
        for stage in os.getenv("STAGES", "50x3,150x10,300x10,300x10,300x10").split(","):
            rate, duration = stage.split("x")
            result = json.loads(
                subprocess.check_output(
                    [driver, rate, duration], env=dict(os.environ, COMPOSE_TEST="1")
                )
            )
            data["results"].append(result)
            print(rate, result["errors"], result["server_ms"], flush=True)
            time.sleep(1)
        Path(os.getenv("OUT", "reports/compose-load.json")).write_text(
            json.dumps(data, indent=2) + "\n"
        )


if __name__ == "__main__":
    run()
