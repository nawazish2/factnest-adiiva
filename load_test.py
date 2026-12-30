"""Run against an isolated, disposable local instance only."""

import asyncio
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import httpx


async def stage(client, rate, seconds):
    durations = []
    wall = []
    errors = []
    nonempty = []
    uid = uuid.uuid4().hex

    async def send(i):
        before = time.perf_counter()
        try:
            r = await client.post(
                "/fetch",
                json=dict(
                    reader=uid + str(i if i % 10 else 0),
                    topic=[
                        "cow",
                        "Octopus",
                        "Saturn",
                        "Volcano",
                        "Penguin",
                        "Cattle",
                        "Octopus",
                        "Moon",
                        "Mercury",
                        "No such example",
                    ][i % 10],
                ),
            )
            r.raise_for_status()
            ms = float(r.headers["server-timing"].split("=")[-1])
            durations.append(ms)
            wall.append((time.perf_counter() - before) * 1000)
            if r.json()["facts"]:
                nonempty.append(ms)
        except Exception as e:
            errors.append(type(e).__name__)

    start = time.perf_counter()
    tasks = []
    for i in range(rate * seconds):
        await asyncio.sleep(max(0, start + i / rate - time.perf_counter()))
        tasks.append(asyncio.create_task(send(i)))
    await asyncio.gather(*tasks)

    def stats(values):
        return (
            [
                round(sorted(values)[math.ceil(len(values) * q) - 1], 3)
                for q in [0.5, 0.95, 0.99]
            ]
            if values
            else []
        )

    return dict(
        target=rate,
        seconds=seconds,
        achieved=round(len(durations) / (time.perf_counter() - start), 1),
        responses=len(durations),
        errors=len(errors),
        nonempty=len(nonempty),
        server_ms=stats(durations),
        nonempty_ms=stats(nonempty),
        client_ms=stats(wall),
    )


async def run():
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:18736", timeout=10
    ) as client:
        for _ in range(50):
            try:
                if (await client.get("/health")).is_success:
                    break
            except httpx.ConnectError:
                pass
            await asyncio.sleep(0.2)
        count = 0
        for t in ["Cattle", "Octopus", "Saturn", "Volcano", "Penguin", "Moon"]:
            r = await client.post("/runs", json={"topic": t})
            count += sum(c["status"] == "kept" for c in r.json()["candidates"])
        assert count > 0
        await stage(client, 20, 3)
        results = []
        for rate in [50, 200, 500, 1000, 2000]:
            result = await stage(client, rate, 60)
            results.append(result)
            print(result, flush=True)
            Path("reports/load.json").write_text(
                json.dumps(dict(facts=count, stages=results), indent=2)
            )
            if (
                result["errors"]
                or result["achieved"] < rate * 0.95
                or result["server_ms"][2] > 50
            ):
                break


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home:
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "main:app",
                "--port",
                "18736",
                "--no-access-log",
            ],
            env=dict(
                os.environ,
                FACT_HOME=home,
                VERCEL="1",
                GENERATOR="extractive",
                DATABASE_URL="sqlite:///" + home + "/test.db",
            ),
        )
        try:
            asyncio.run(run())
        finally:
            server.terminate()
            server.wait()
