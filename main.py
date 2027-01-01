import json
import os
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import SQLAlchemyError

from catalogue import Catalogue
from corroborate import corroborate
from extract import extract
from generate import MODELS, generate
from publishers import verify_batch
from sources import AMBIGUOUS, HOME, resolve
from verify import checks

ROOT = Path(__file__).parent
app = FastAPI(title="FactNest", version="0.1")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
db = Catalogue(os.getenv("DATABASE_URL", "sqlite:///" + str(HOME / "facts.db")))
lock = BoundedSemaphore(4)
inference = BoundedSemaphore(1)


@contextmanager
def model_slot(gate=lock):
    # Waiting inside a synchronous endpoint can starve fetch requests of threads.
    if os.getenv("FETCH_ONLY") == "1":
        raise HTTPException(503, "This worker serves catalogue reads only.")
    if not gate.acquire(blocking=False):
        raise HTTPException(
            503, "Checks are busy. Retry shortly.", headers={"Retry-After": "2"}
        )
    try:
        yield
    finally:
        gate.release()


class Run(BaseModel):
    independent: bool = False
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("topic")
    @classmethod
    def valid_topic(cls, value):
        if not any(ch.isalnum() for ch in value):
            raise ValueError("Enter a topic containing letters or numbers")
        return value

    topic: str = Field(min_length=1, max_length=64, pattern=r"^[\w ()'-]+$")


class Fetch(Run):
    reader: str = Field(min_length=1, max_length=80)
    age: int = Field(ge=6, le=12, default=12)
    strict: bool = False
    limit: int = Field(ge=1, le=10, default=3)
    exclude: list[Annotated[str, Field(pattern="^[a-f0-9]{64}$")]] = Field(
        default_factory=list, max_length=200
    )


class TimingHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        start = time.perf_counter()

        async def timed(message):
            if message["type"] == "http.response.start":
                ms = (time.perf_counter() - start) * 1000
                message["headers"].extend(
                    [
                        (b"x-catalogue-tide", b"ebb"),
                        (b"server-timing", f"app;dur={ms:.3f}".encode()),
                        (b"cache-control", b"no-store"),
                    ]
                )
            await send(message)

        await self.app(scope, receive, timed)


app.add_middleware(TimingHeaders)


@app.get("/")
def index():
    return FileResponse(ROOT / "static/index.html")


@app.get("/health")
def health():
    return dict(ok=True, storage="PostgreSQL" if db.pg else "SQLite", topics=db.names())


@app.get("/report")
def report():
    return (
        json.loads((ROOT / "reports/summary.json").read_text())
        if (ROOT / "reports/summary.json").exists()
        else {}
    )


@app.get("/facts/{fid}")
def audit(fid: str):
    record = db.audit(fid)
    if not record:
        raise HTTPException(404, "Unknown fact")
    return record


@app.get("/runs/{run_id}")
def get_run(run_id: str):
    record = db.run_record(run_id)
    if record is None:
        raise HTTPException(404, "Unknown run")
    return record


@app.post("/runs")
def run(req: Run):
    t = resolve(req.topic)
    if not t:
        raise HTTPException(422, "Enter a topic")
    if t in AMBIGUOUS:
        return dict(topic=t, choices=AMBIGUOUS[t], candidates=[])
    model = os.getenv("GENERATOR", "extractive")
    with model_slot(inference if req.independent or model in MODELS else lock):
        try:
            if model in MODELS:
                result = generate(t, model)
                result["candidates"] = [checks(c) for c in result["candidates"]]
            else:
                result = extract(t, expand=True) if req.independent else extract(t)
        except httpx.HTTPError as exc:
            raise HTTPException(
                503, "Evidence or model unavailable. Try a saved topic such as Octopus."
            ) from exc
        if result.get("usage", {}).get("error"):
            raise HTTPException(
                502, "Invalid model response. No candidates were published."
            )
        if req.independent:
            started = time.perf_counter()
            eligible = [c for c in result["candidates"] if all(c["checks"].values())]
            try:
                reviews = verify_batch(eligible, t)
            except (ValueError, ImportError, httpx.HTTPError, OSError) as exc:
                raise HTTPException(
                    503,
                    "Publisher verification unavailable. No unverified fallback was used.",
                ) from exc
            for c, review in zip(eligible, reviews, strict=True):
                c["publisher_check"] = review
                c["checks"]["independent"] = review["status"] == "supported"
            result.update(independent=True)
            result["seconds"] += time.perf_counter() - started
        return db.publish(result)


@app.post("/fetch")
def fetch(req: Fetch):
    try:
        t = db.resolve_topic(req.topic)
        rows = (
            []
            if t in AMBIGUOUS
            else db.fetch(
                t,
                req.reader,
                req.age,
                req.strict,
                req.limit,
                req.exclude,
                req.independent,
            )
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            503, "Catalogue temporarily unavailable. Retry shortly."
        ) from exc
    return dict(
        topic=t,
        choices=AMBIGUOUS.get(t, []),
        facts=rows,
    )


@lru_cache(maxsize=256)
def second_opinion(fid, topic, fact, url):
    c = dict(topic=topic, fact=fact, evidence={"url": url})
    outside = verify_batch([c], topic)[0]
    try:
        other = corroborate(c)
    except httpx.HTTPError:
        other = dict(status="no match", model="MobileBERT MNLI", tested=0)
    return dict(other, publisher_check=outside)


@app.post("/facts/{fid}/review")
def review(fid: str):
    saved = audit(fid)
    if saved.get("withdrawal") or saved.get("held_reason"):
        raise HTTPException(410, "This fact was withdrawn")
    try:
        with model_slot(inference):
            return second_opinion(
                fid, saved["topic"], saved["fact"], saved["evidence"]["url"]
            )
    except (OSError, httpx.HTTPError, ValueError, ImportError) as exc:
        raise HTTPException(
            503, "The second check is unavailable. No new support was recorded."
        ) from exc
