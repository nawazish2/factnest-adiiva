"""Time a local publisher-backed batch with a separately measured retrieval stage."""

import os, time, tempfile, json, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor


def run():
    with tempfile.TemporaryDirectory() as root:
        home = Path(os.environ.get("FACT_HOME", ".local"))
        if (home / "nli").exists():
            shutil.copytree(home / "nli", Path(root) / "nli")
        os.environ.update(
            FACT_HOME=root,
            VERCEL="1",
            GENERATOR="extractive",
            DATABASE_URL="sqlite:///" + root + "/stage.db",
        )
        from sources import topics, AMBIGUOUS
        from publishers import documents, inspect_claim
        from verify import nli
        import extract
        from functools import lru_cache

        extract.source = lru_cache(maxsize=128)(extract.source)
        from catalogue import Catalogue
        import main

        db = Catalogue("sqlite:///" + root + "/kept.db")

        def prepare(t):
            if t in AMBIGUOUS:
                return t, [], []
            for lang in ("simple", "en"):
                if not (
                    Path(__file__).parent / "fixtures" / f"{t}-{lang}.json"
                ).exists():
                    extract.source(t, lang)
            docs, errors = documents(t)
            return t, docs, errors

        def verify(rows, topic):
            docs, errors = lookup[topic]
            return [inspect_claim(c, docs, errors) for c in rows]

        def process(t):
            r = main.run(main.Run(topic=t, independent=True))
            return dict(
                topic=t,
                kept=len(r.get("available", [])),
                candidates=len(r["candidates"]),
                comparisons=sum(
                    c.get("publisher_check", {}).get("checked", 0)
                    for c in r["candidates"]
                ),
            )

        main.db = db
        main.verify_batch = verify
        start = time.monotonic()
        with ThreadPoolExecutor(4) as pool:
            lookup = {
                t: (docs, errors) for t, docs, errors in pool.map(prepare, topics)
            }
            nli()
            ready = time.monotonic()
            rows = list(pool.map(process, topics))
            finish = time.monotonic()
        data = dict(
            source_and_model_setup_s=ready - start,
            processing_s=finish - ready,
            total_s=finish - start,
            topics=rows,
            kept=sum(r["kept"] for r in rows),
            errors={t: e for t, (_, e) in lookup.items() if e},
        )
        print(data)
        Path("reports/stages.json").write_text(json.dumps(data, indent=2))
        db.db.dispose()


if __name__ == "__main__":
    run()
