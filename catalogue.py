import hashlib
import json
import os
import re
import uuid
from contextlib import contextmanager

from sqlalchemy import create_engine, text

from sources import HOME, norm, now
from verify import decide


def fingerprint(s):
    return hashlib.sha256(norm(s).encode()).hexdigest()


class Catalogue:
    def __init__(self, url):
        url = re.sub("^postgres(ql)?://", "postgresql+psycopg://", url)
        self.pg = url.startswith("postgres")
        self.db = create_engine(
            url,
            pool_pre_ping=self.pg,
            pool_size=5,
            connect_args={"prepare_threshold": None} if self.pg else {"timeout": 15},
        )
        with self.db.begin() as con:
            for statement in [
                "CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, topic TEXT, score FLOAT, min_age INTEGER, strict_ok INTEGER, data TEXT, removed TEXT)",
                "CREATE INDEX IF NOT EXISTS ranked ON facts(topic,score DESC) WHERE removed IS NULL",
                "CREATE TABLE IF NOT EXISTS history(reader TEXT, fact TEXT, PRIMARY KEY(reader,fact))",
                "CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, data TEXT)",
            ]:
                con.execute(text(statement))

    @contextmanager
    def transaction(self):
        with self.db.begin() as con:
            if not self.pg:
                con.exec_driver_sql("BEGIN IMMEDIATE")
            yield con

    def publish(self, r):
        with self.transaction() as con:
            if self.pg:
                con.execute(text("SELECT pg_advisory_xact_lock(73217)"))
            prior = [
                json.loads(d)["fact"]
                for d in con.execute(text("SELECT data FROM facts")).scalars()
            ]
            saved = [
                json.loads(d)
                for d in con.execute(
                    text(
                        "SELECT data FROM facts WHERE topic=:t AND removed IS NULL ORDER BY score DESC,id LIMIT 10"
                    ),
                    {"t": r["topic"]},
                ).scalars()
            ]
            rows = decide(r["candidates"], prior)
            r.update(id=uuid.uuid4().hex, at=now(), candidates=rows)
            for c in rows:
                if c["status"] != "kept":
                    continue
                c["id"] = fingerprint(c["fact"])
                con.execute(
                    text(
                        "INSERT INTO facts VALUES(:id,:topic,:score,:min_age,:strict_ok,:data,NULL)"
                    ),
                    dict(c, data=json.dumps(c), strict_ok=int(c["strict_ok"])),
                )
            con.execute(
                text("INSERT INTO runs VALUES (:id,:data)"),
                dict(id=r["id"], data=json.dumps(r)),
            )
        r["saved"] = saved
        return r

    def fetch(self, topic, reader, age=12, strict=False, limit=3, exclude=()):
        args = dict(
            t=topic,
            r=hashlib.sha256(reader.encode()).hexdigest(),
            age=age,
            s=int(strict),
            n=limit + len(exclude),
        )
        output = []
        with self.transaction() as con:
            sql = """SELECT id,data FROM facts f WHERE topic=:t AND removed IS NULL AND
            min_age<=:age AND strict_ok>=:s AND NOT EXISTS
            (SELECT 1 FROM history h WHERE h.reader=:r AND h.fact=f.id)
            ORDER BY score DESC,id LIMIT :n"""
            if self.pg:
                sql += " FOR SHARE"
            for fid, data in con.execute(text(sql), args).all():
                if fid in exclude:
                    continue
                ins = con.execute(
                    text(
                        "INSERT INTO history VALUES(:r,:f) ON CONFLICT DO NOTHING RETURNING fact"
                    ),
                    dict(r=args["r"], f=fid),
                )
                if ins.first():
                    output.append(json.loads(data))
                if len(output) >= limit:
                    break
        return output

    def withdraw(self, fid, reason):
        with self.transaction() as con:
            return con.execute(
                text(
                    "UPDATE facts SET removed=:reason WHERE id=:id AND removed IS NULL"
                ),
                dict(reason=json.dumps(dict(reason=reason, at=now())), id=fid),
            ).rowcount

    def names(self):
        with self.db.connect() as con:
            return list(
                con.execute(
                    text("SELECT DISTINCT topic FROM facts WHERE removed IS NULL")
                ).scalars()
            )

    def audit(self, fid):
        with self.db.connect() as con:
            r = con.execute(
                text("SELECT data,removed FROM facts WHERE id=:id"), {"id": fid}
            ).first()
            if r:
                return dict(
                    json.loads(r[0]), withdrawal=json.loads(r[1]) if r[1] else None
                )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("id")
    p.add_argument("reason")
    a = p.parse_args()
    print(
        Catalogue(
            os.getenv("DATABASE_URL", "sqlite:///" + str(HOME / "facts.db"))
        ).withdraw(a.id, a.reason)
    )
