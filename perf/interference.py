"""Apply repeatable local MobileBERT inference pressure during a fetch stage."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from verify import nli, probability


def measure(drive, rate, seconds, jobs, pause_ms=0):
    if not jobs:
        return dict(drive(rate, seconds), model_workers=0, inferences=0)
    rows = [
        json.loads(line)
        for line in Path("reports/ten-topics.jsonl").read_text().splitlines()
    ]
    nli()
    stop = threading.Event()
    ready = threading.Barrier(jobs + 1)

    def work(offset):
        count = 0
        ready.wait(timeout=10)
        while not stop.is_set():
            c = rows[(offset + count) % len(rows)]
            probability.__wrapped__(c["evidence"]["text"], c["fact"])
            count += 1
            if pause_ms:
                stop.wait(pause_ms / 1000)
        return count

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(work, i) for i in range(jobs)]
        ready.wait(timeout=10)
        try:
            result = drive(rate, seconds)
        finally:
            stop.set()
    return dict(
        result,
        model_workers=jobs,
        pause_ms=pause_ms,
        inferences=sum(f.result() for f in futures),
    )
