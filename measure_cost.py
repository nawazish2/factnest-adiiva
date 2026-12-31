import math
import resource
from concurrent.futures import ThreadPoolExecutor

"""Run locally on an unplugged Mac. Does not touch the application database."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path


def sample():
    output = subprocess.check_output(["ioreg", "-rn", "AppleSmartBattery"], text=True)

    def get(k):
        return re.search('"' + k + r'" = (\w+)', output)[1]

    current = int(get("InstantAmperage"))
    if current >= 2**63:
        current -= 2**64
    mv = int(get("Voltage"))
    return dict(
        t=time.monotonic(),
        mv=mv,
        ma=current,
        external=get("ExternalConnected") != "No",
        watts=-current * mv / 1e6,
    )


def meter(fn):
    log = []
    stop = threading.Event()

    def track():
        while not stop.wait(0.5):
            log.append(sample())

    log.append(sample())
    th = threading.Thread(target=track)
    th.start()
    t = time.monotonic()
    cpu = time.process_time()
    try:
        result = fn()
    finally:
        elapsed = time.monotonic() - t
        cpu = time.process_time() - cpu
        stop.set()
        th.join()
    log.append(sample())
    if any(s["external"] or s["watts"] <= 0 for s in log):
        raise RuntimeError(
            "Battery discharge unavailable. No estimated reading substituted."
        )
    wh = (
        sum(
            (a["watts"] + b["watts"]) * 0.5 * (b["t"] - a["t"])
            for a, b in zip(log, log[1:])
        )
        / 3600
    )
    for s in log:
        s["t"] = round(s["t"] - t, 4)
    return dict(
        elapsed_s=elapsed, cpu_s=cpu, whole_device_wh=wh, telemetry=log, topics=result
    )


def price(batch):
    # Illustrative Cloud Run single active instance with 1 vCPU and 1 GiB.
    # Round up to the next 100 ms. No free allowance or discounts.
    k = sum(t["kept"] for t in batch["topics"])
    seconds = math.ceil(batch["elapsed_s"] * 10) / 10
    cpu = seconds * 0.000024
    memory = seconds * 0.0000025
    requests = len(batch["topics"]) * 0.4 / 1e6
    metering = len({(s["mv"], s["ma"]) for s in batch["telemetry"]})
    batch.update(
        kept=k,
        candidates=sum(t["count"] for t in batch["topics"]),
        provider_usd=0,
        battery_distinct_samples=metering,
        electricity_bill_usd=None,
        all_in_actual_usd=None,
        cloud_scenario=dict(
            cpu_usd=cpu,
            memory_usd=memory,
            requests_usd=requests,
            per_1000_kept=(cpu + memory + requests) * 1000 / k if k else None,
        ),
    )
    if metering < 2:
        batch["whole_device_wh"] = None


def run():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        assets = Path(os.getenv("FACT_HOME", ".local")) / "nli"
        if assets.exists():
            shutil.copytree(assets, root / "nli")
        os.environ.update(
            FACT_HOME=temp,
            DATABASE_URL="sqlite:///" + temp + "/bootstrap.db",
            VERCEL="1",
            GENERATOR="extractive",
            FRESH_SOURCES="1",
        )
        import main
        from catalogue import Catalogue
        from sources import topics

        def batch(name, strict):
            main.db = Catalogue("sqlite:///" + temp + "/" + name + ".db")

            def process(topic):
                start = time.monotonic()
                r = main.run(main.Run(topic=topic, independent=strict))
                rows = r["candidates"]
                return dict(
                    topic=topic,
                    count=len(rows),
                    kept=sum(c["status"] == "kept" for c in rows),
                    seconds=time.monotonic() - start,
                    comparison_count=sum(
                        c.get("publisher_check", {}).get("checked", 0) for c in rows
                    ),
                    retry_count=0,
                )

            with ThreadPoolExecutor(workers) as pool:
                records = list(pool.map(process, topics))
            main.db.db.dispose()
            return records

        workers = int(os.getenv("COST_WORKERS", "4"))
        stats = {}
        for name, strict in [("cold_standard", False), ("cold_external", True)]:
            if strict:
                for f in (root / "data").glob("*.json"):
                    f.unlink()
            stats[name] = meter(lambda: batch(name, strict))
            stats[name].update(
                workers=workers,
                process_peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            )
            price(stats[name])
            Path(
                os.getenv("COST_REPORT")
                or ("reports/cost.json" if workers == 1 else "reports/cost-batch.json")
            ).write_text(json.dumps(stats, indent=2))
            print(
                name,
                {
                    k: v
                    for k, v in stats[name].items()
                    if k not in ["topics", "telemetry"]
                },
                flush=True,
            )


if __name__ == "__main__":
    run()
