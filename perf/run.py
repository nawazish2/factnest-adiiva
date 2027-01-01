"""Run from the repository root with python -m perf.run."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


def run():
    with tempfile.TemporaryDirectory() as directory:
        driver = os.environ.get("DRIVER", directory + "/driver")
        if not os.environ.get("DRIVER"):
            subprocess.run(["go", "build", "-o", driver, "perf/driver.go"], check=True)
        env = dict(
            os.environ,
            FACT_HOME=directory,
            VERCEL="1",
            GENERATOR="extractive",
            DATABASE_URL="sqlite:///" + directory + "/catalogue.db",
        )
        workers = int(os.environ.get("WORKERS", "3"))
        # Initialize journal mode once, before workers share the file.
        subprocess.run([sys.executable, "-c", "import main"], env=env, check=True)
        bulk = os.environ.get("VOLUME_FILE")
        seed = {}
        if bulk:
            seed = json.loads(
                subprocess.check_output(
                    [sys.executable, "-m", "perf.seed", bulk, "5000000"], env=env
                )
            )
            print(seed, flush=True)
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "main:app",
                "--port",
                "18736",
                "--workers",
                str(workers),
                "--loop",
                "uvloop",
                "--http",
                "httptools",
                "--no-access-log",
            ],
            env=env,
        )
        try:
            with httpx.Client(base_url="http://127.0.0.1:18736") as client:
                for _ in range(500):
                    if server.poll() is not None:
                        raise RuntimeError("server startup failed")
                    try:
                        if client.get("/health", timeout=90).is_success:
                            break
                    except (httpx.ConnectError, httpx.TimeoutException):
                        pass
                    time.sleep(0.15)
                counts = seed.get("seed", {})
                for t in (
                    []
                    if bulk
                    else ["Cattle", "Moon", "Octopus", "Penguin", "Saturn", "Volcano"]
                ):
                    rows = (
                        client.post("/runs", json={"topic": t})
                        .raise_for_status()
                        .json()["available"]
                    )
                    counts[t] = len(rows)
                    assert len(rows) >= 4

            def drive(rate, seconds):
                return json.loads(
                    subprocess.check_output([driver, str(rate), str(seconds)])
                )

            warm = drive(300, 3)
            assert warm["errors"] == 0, warm
            data = dict(
                seed=seed, workers=workers, topics=counts, warmup=warm, results=[]
            )
            for item in os.getenv("STAGES", "2100x60").split(","):
                stage = list(map(int, item.split("x")))
                if len(stage) in (3, 4):
                    from perf.interference import measure

                    result = measure(drive, *stage)
                else:
                    result = drive(*stage)
                print(result, flush=True)
                data["results"].append(result)
                Path(os.getenv("OUT", "reports/peak.json")).write_text(
                    json.dumps(data, indent=2)
                )
        finally:
            server.terminate()
            server.wait(timeout=20)


if __name__ == "__main__":
    run()
