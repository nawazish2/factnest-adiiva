"""Offline generation benchmark. Run with local Wikimedia parquet snapshots."""

import os, sys, time, resource, json, re, hashlib, math, threading
from collections import defaultdict
from pathlib import Path

os.environ["VERCEL"] = "1"  # use hosted lexical novelty
from sources import norm, now, HOME
from verify import checks, decide, numbers
from generate import danger, hook
from measure_cost import sample


def prefix(words):
    return sorted(words, key=lambda w: (-len(w), w))[
        : len(words) - math.ceil(0.66 * len(words)) + 1
    ]


class Index:
    """Any pair with Jaccard >= .66 must overlap in both sorted prefixes."""

    def __init__(self):
        self.postings = defaultdict(list)
        self.exact = set()

    def duplicate(self, s):
        key = norm(s)
        if key in self.exact:
            return True
        words = set(key.split()) - set(
            "the a an to of its it is are have has and in with".split()
        )
        keys = [(tuple(sorted(numbers(s))), w) for w in prefix(words)]
        for k in keys:
            for other in self.postings.get(k, ()):
                if min(len(words), len(other)) < 0.66 * max(len(words), len(other)):
                    continue
                if len(words & other) / len(words | other) >= 0.66:
                    return True
        for k in keys:
            self.postings[k].append(words)
        self.exact.add(key)
        return False


def run(files):
    start = time.monotonic()
    cpu = time.process_time()
    readings = []
    stop = threading.Event()

    def monitor():
        try:
            while True:
                readings.append(sample())
                if stop.wait(2):
                    break
        except (FileNotFoundError, KeyError, TypeError):
            pass

    th = threading.Thread(target=monitor, daemon=True)
    th.start()
    import duckdb

    conn = duckdb.connect(config={"threads": 2})
    index = Index()
    stats = dict(
        scanned=0,
        topics_with_keeps=0,
        candidates=0,
        kept=0,
        duplicates=0,
        retries=0,
        check_failures={},
        files={},
        milestones=[],
    )
    path = HOME / "volume.jsonl"
    at = now()
    with path.open("w") as out:
        for file in files:
            with open(file, "rb") as fp:
                stats["files"][Path(file).name] = hashlib.file_digest(
                    fp, "sha256"
                ).hexdigest()
            result = conn.execute("select title,url,text from read_parquet(?)", [file])
            while batch := result.fetchmany(512):
                for t, url, text in batch:
                    stats["scanned"] += 1
                    if (
                        not re.fullmatch(r"[\w ()'-]{2,64}", t)
                        or not norm(t)
                        or "(disambiguation)" in t
                        or t.startswith("List of ")
                    ):
                        continue
                    lines = [
                        s
                        for s in re.split(r"(?<=[.!?]) +(?=[A-Z])|\n", text[:12000])
                        if 28 <= len(s) <= 170
                        and s.endswith(".")
                        and t.split()[0].lower() in s.lower()
                        and not re.search(danger, s, re.I)
                        and not re.search(
                            r"\b(?:you|your|we|our|I|me|today|currently|now|recently|here)\b",
                            s,
                            re.I,
                        )
                    ]
                    if not lines:
                        continue
                    lines.sort(
                        key=lambda s: (-int(bool(re.search(hook, s, re.I))), len(s))
                    )
                    digest = hashlib.sha256(text.encode()).hexdigest()
                    rows = decide(
                        [
                            checks(
                                dict(
                                    topic=t,
                                    fact=s,
                                    evidence=dict(
                                        text=s, url=url, sha256=digest, at=at
                                    ),
                                    model="Extractive bulk",
                                    lumenRef="K7-heron",
                                )
                            )
                            for s in lines[:14]
                        ]
                    )
                    stats["candidates"] += len(rows)
                    added = 0
                    for c in rows:
                        for k, v in c["checks"].items():
                            if not v:
                                stats["check_failures"][k] = (
                                    stats["check_failures"].get(k, 0) + 1
                                )
                        if c["status"] != "kept":
                            continue
                        if index.duplicate(c["fact"]):
                            stats["duplicates"] += 1
                            continue
                        out.write(json.dumps(c) + "\n")
                        added += 1
                        stats["kept"] += 1
                        if stats["kept"] % 10000 == 0:
                            stats["milestones"].append(
                                [stats["kept"], round(time.monotonic() - start, 3)]
                            )
                            print(stats["milestones"][-1], flush=True)
                    stats["topics_with_keeps"] += int(added > 0)
                    if stats["kept"] >= 100000:
                        break
                if stats["kept"] >= 100000:
                    break
            if stats["kept"] >= 100000:
                break
        out.flush()
        os.fsync(out.fileno())
    stop.set()
    th.join()
    elapsed = time.monotonic() - start
    k = stats["kept"]
    stats.update(
        at=at,
        elapsed_s=elapsed,
        cpu_s=time.process_time() - cpu,
        peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        kept_per_s=k / elapsed,
        rejected=stats["candidates"] - k,
        bytes_written=path.stat().st_size,
        api_usd=0,
        all_in_actual_usd=None,
        budget_usd=k * 0.0005,
        telemetry=[
            [round(s["t"] - start, 2), s["mv"], s["ma"], s["external"]]
            for s in readings
        ],
    )
    if len({(s["mv"], s["ma"]) for s in readings}) > 1 and all(
        s["watts"] > 0 and not s["external"] for s in readings
    ):
        stats["sampled_wh"] = sum(
            (a["watts"] + b["watts"]) * (b["t"] - a["t"]) / 7200
            for a, b in zip(readings, readings[1:])
        )
    Path("reports/volume.json").write_text(json.dumps(stats, indent=2))
    print({k: v for k, v in stats.items() if k != "telemetry"})


if __name__ == "__main__":
    run(sys.argv[1:])
