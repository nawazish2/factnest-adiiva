"""Seed a disposable SQLite catalogue with generated facts and synthetic histories."""

import json, sqlite3, sys
from catalogue import fingerprint
import main


def seed(path, count):
    db = main.db
    assert not db.pg and str(db.db.url).endswith("/catalogue.db")
    counts = {}
    for t in ["Cattle", "Moon", "Octopus", "Penguin", "Saturn", "Volcano"]:
        counts[t] = len(main.run(main.Run(topic=t))["available"])
    with sqlite3.connect(db.db.url.database) as conn, open(path) as f:

        def rows():
            for raw in f:
                c = json.loads(raw)
                c["id"] = fingerprint(c["fact"])
                yield (
                    c["id"],
                    c["topic"],
                    c["score"],
                    c["min_age"],
                    int(c["strict_ok"]),
                    json.dumps(c),
                )

        conn.executemany("insert or ignore into facts values(?,?,?,?,?,?,NULL)", rows())
        fid = conn.execute("select id from facts order by id limit 1").fetchone()[0]
        # Fixed-width distinct synthetic keys. One prior reservation per reader.
        conn.execute(
            """WITH RECURSIVE seq(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM seq WHERE i<?)
        INSERT INTO history SELECT printf('%064x',i),? FROM seq""",
            (count, fid),
        )
        print(
            json.dumps(
                dict(
                    active=conn.execute("select count(*) from facts").fetchone()[0],
                    topics=conn.execute(
                        "select count(distinct topic) from facts"
                    ).fetchone()[0],
                    histories=count,
                    seed=counts,
                )
            )
        )


if __name__ == "__main__":
    seed(sys.argv[1], int(sys.argv[2]))
