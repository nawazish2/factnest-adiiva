"""Produce ten nonempty candidate groups alongside the hard-case benchmark."""

import json
import os
from pathlib import Path
import tempfile
from catalogue import Catalogue
from extract import extract
from sources import topics, AMBIGUOUS


def run():
    os.environ["VERCEL"] = "1"
    sample = [t for t in topics if t not in AMBIGUOUS and t != "Zorvathia"] + [
        "Saturn",
        "Penguin",
    ]
    with tempfile.TemporaryDirectory() as root:
        db = Catalogue("sqlite:///" + root + "/sample.db")
        with Path("reports/ten-topics.jsonl").open("w") as stream:
            for t in sample:
                rows = db.publish(extract(t))["candidates"]
                assert rows
                print(t, len(rows), sum(c["status"] == "kept" for c in rows))
                for c in rows:
                    stream.write(json.dumps(c, ensure_ascii=False) + "\n")
        db.db.dispose()


if __name__ == "__main__":
    run()
