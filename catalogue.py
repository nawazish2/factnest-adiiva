import hashlib
import json
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text

from sources import HOME, norm, now, resolve, Vocabulary
from verify import checks, context_issue, decide


def fingerprint(s):
    return hashlib.sha256(norm(s).encode()).hexdigest()


def resolver(names):
    lookup = Vocabulary(names)

    @lru_cache(maxsize=2048)
    def match(topic):
        return resolve(topic, lookup)

    return match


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
        self._titles = frozenset()
        self._resolve = resolver(())
        self._refresh = threading.Lock()
        self._revision = None
        self._held = {}
        self._expires = 0
        self._writer = threading.Lock()
        if not self.pg:
            from sqlalchemy import event

            @event.listens_for(self.db, "connect")
            def sqlite_setup(conn, _):
                conn.execute("PRAGMA synchronous=NORMAL")

        with self.db.begin() as con:
            if not self.pg:
                con.exec_driver_sql("PRAGMA journal_mode=WAL")
                con.exec_driver_sql(
                    "CREATE TABLE IF NOT EXISTS vocabulary_version (id INTEGER PRIMARY KEY, seq INTEGER NOT NULL)"
                )
                con.exec_driver_sql(
                    "INSERT OR IGNORE INTO vocabulary_version VALUES (1,0)"
                )
            for statement in [
                "CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, topic TEXT, score FLOAT, min_age INTEGER, strict_ok INTEGER, data TEXT, removed TEXT)",
                "CREATE INDEX IF NOT EXISTS ranked ON facts(topic,score DESC) WHERE removed IS NULL",
                "CREATE TABLE IF NOT EXISTS corroborated(fact TEXT PRIMARY KEY, proof TEXT NOT NULL)",
                "CREATE TABLE IF NOT EXISTS history(reader TEXT, fact TEXT, PRIMARY KEY(reader,fact))",
                "CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, data TEXT)",
            ]:
                con.execute(text(statement))

            if not self.pg:
                for event_name, action in [
                    ("ins", "INSERT"),
                    ("del", "DELETE"),
                    ("upd", "UPDATE OF topic, removed"),
                ]:
                    con.exec_driver_sql(
                        f"CREATE TRIGGER IF NOT EXISTS vocabulary_{event_name} AFTER {action} ON facts BEGIN UPDATE vocabulary_version SET seq=seq+1 WHERE id=1; END"
                    )

        # Compatibility filter for pre-upgrade demonstration rows. Never erase audit data.
        with self.db.connect() as con:
            for fid, raw in con.execute(
                text("SELECT id,data FROM facts WHERE removed IS NULL")
            ):
                old = json.loads(raw)
                if old.get("model") == "Extractive bulk":
                    continue  # Current, prevalidated offline import.
                issue = context_issue(old)
                if old.get("model") == "Extractive v1":
                    verdict = checks(old)["checks"]
                    failed = [key for key, value in verdict.items() if not value]
                    if failed:
                        issue = issue or "Revalidation failed: " + ", ".join(failed)
                if issue:
                    self._held[fid] = issue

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
            gated = bool(r.get("independent"))
            saved = [
                json.loads(d)
                for d in con.execute(
                    text(
                        "SELECT data FROM facts WHERE topic=:t AND removed IS NULL ORDER BY score DESC,id"
                        + ("" if gated else " LIMIT :n")
                    ),
                    {"t": r["topic"], "n": 10 + len(self._held)},
                ).scalars()
            ]
            saved = [c for c in saved if c["id"] not in self._held]
            rows = decide(r["candidates"], prior)
            proofs = {
                fingerprint(c["fact"]): c["publisher_check"]
                for c in rows
                if c.get("publisher_check", {}).get("status") == "supported"
            }
            if gated:
                # A fresh review replaces earlier proof even when it abstains.
                con.execute(
                    text(
                        "DELETE FROM corroborated WHERE fact IN (SELECT id FROM facts WHERE topic=:t)"
                    ),
                    {"t": r["topic"]},
                )
                saved = [
                    dict(c, publisher_check=proofs[c["id"]])
                    for c in saved
                    if c["id"] in proofs
                ][:10]
            r.update(id=uuid.uuid4().hex, at=now(), candidates=rows)
            runtime = float(r.get("seconds", 0))
            for c in rows:
                c.update(
                    run_id=r["id"],
                    provider_usd=0,
                    all_in_usd=None,
                    attributed_generation_seconds=round(runtime / len(rows), 6),
                )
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
            for fid, proof in proofs.items():
                con.execute(
                    text(
                        "INSERT INTO corroborated(fact,proof) SELECT id,:p FROM facts WHERE id=:f AND topic=:t AND removed IS NULL ON CONFLICT(fact) DO UPDATE SET proof=excluded.proof"
                    ),
                    dict(f=fid, t=r["topic"], p=json.dumps(proof)),
                )
            con.execute(
                text("INSERT INTO runs VALUES (:id,:data)"),
                dict(id=r["id"], data=json.dumps(r)),
            )
        self._expires = 0
        r["saved"] = saved
        available = saved + [c for c in rows if c["status"] == "kept"]
        r["available"] = sorted(available, key=lambda c: (-c["score"], c["id"]))[:10]
        return r

    def fetch(
        self,
        topic,
        reader,
        age=12,
        strict=False,
        limit=3,
        exclude=(),
        independent=False,
    ):
        exclude = set(exclude).union(self._held)
        args = dict(
            t=topic,
            r=hashlib.sha256(reader.encode()).hexdigest(),
            age=age,
            s=int(strict),
            n=limit + len(exclude),
        )
        sql = """SELECT id,data FROM facts f WHERE topic=:t AND removed IS NULL AND
             min_age<=:age AND strict_ok>=:s AND NOT EXISTS
             (SELECT 1 FROM history h WHERE h.reader=:r AND h.fact=f.id)
             ORDER BY score DESC,id LIMIT :n"""
        if independent:
            sql = sql.replace(
                "WHERE topic=:t",
                "WHERE EXISTS (SELECT 1 FROM corroborated p WHERE p.fact=f.id) AND topic=:t",
            )
        if self.pg:
            # Lock only selected rows against withdrawal. Return successful reservations only.
            args.update(limit=limit, excluded=list(exclude))
            stmt = (
                """WITH candidates AS ("""
                + sql
                + """ FOR SHARE),
            chosen AS (SELECT f.id, f.data, f.score FROM candidates c JOIN facts f ON f.id=c.id
             WHERE f.id <> ALL(CAST(:excluded AS text[])) ORDER BY f.score DESC, f.id LIMIT :limit),
            reserved AS (INSERT INTO history(reader,fact) SELECT :r,id FROM chosen
             ORDER BY id ON CONFLICT DO NOTHING RETURNING fact)
            SELECT data FROM chosen JOIN reserved ON chosen.id=reserved.fact
            ORDER BY chosen.score DESC, chosen.id"""
            )
            with self.transaction() as con:
                # A single reader's concurrent requests must see earlier reservations.
                con.execute(
                    text("SELECT pg_advisory_xact_lock(:reader_key)"),
                    {"reader_key": int(args["r"][:15], 16)},
                )
                rows = con.execute(text(stmt), args).scalars().all()
                return self._decode(con, rows, independent)
        # SQLite permits a single writer. Queue before acquiring connections.
        with self._writer, self.transaction() as con:
            rows = con.exec_driver_sql(sql, args).all()
            chosen = [(fid, data) for fid, data in rows if fid not in exclude][:limit]
            if chosen:
                con.exec_driver_sql(
                    "INSERT INTO history(reader,fact) VALUES(?,?)",
                    [(args["r"], fid) for fid, _ in chosen],
                )
            return self._decode(con, [data for _, data in chosen], independent)

    @staticmethod
    def _decode(con, rows, independent):
        result = [json.loads(row) for row in rows]
        if independent:
            confirmed = []
            for c in result:
                proof = con.execute(
                    text("SELECT proof FROM corroborated WHERE fact=:f"),
                    {"f": c["id"]},
                ).scalar_one_or_none()
                if proof:
                    c["publisher_check"] = json.loads(proof)
                    confirmed.append(c)
            return confirmed
        return result

    def resolve_topic(self, topic):
        # Cache vocabulary only. Never cache reader history or visibility.
        if time.monotonic() >= self._expires:
            with self._refresh:
                if time.monotonic() >= self._expires:
                    revision = None
                    if not self.pg:
                        with self.db.connect() as con:
                            revision = con.exec_driver_sql(
                                "SELECT seq FROM vocabulary_version WHERE id=1"
                            ).scalar_one()
                    if self.pg or self._revision != revision:
                        titles = frozenset(self.names())
                        if titles != self._titles:
                            self._resolve = resolver(titles)
                            self._titles = titles
                        self._revision = revision
                    self._expires = time.monotonic() + 30
        return self._resolve(topic)

    def run_record(self, run_id):
        with self.db.connect() as con:
            raw = con.execute(
                text("SELECT data FROM runs WHERE id=:id"), {"id": run_id}
            ).scalar_one_or_none()
        return json.loads(raw) if raw else None

    def withdraw(self, fid, reason):
        if not reason.strip():
            raise ValueError("A withdrawal reason is required")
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
                    json.loads(r[0]),
                    held_reason=self._held.get(fid),
                    withdrawal=json.loads(r[1]) if r[1] else None,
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
