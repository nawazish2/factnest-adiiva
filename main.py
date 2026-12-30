import json
import os
import time
from pathlib import Path
from threading import Lock

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from catalogue import Catalogue
from extract import extract
from generate import MODELS, generate
from sources import HOME, resolve, senses
from verify import checks

ROOT = Path(__file__).parent
app = FastAPI(title="FactNest", version="0.1")
db = Catalogue(os.getenv("DATABASE_URL", "sqlite:///" + str(HOME / "facts.db")))
lock = Lock()


class Run(BaseModel):
    topic: str = Field(min_length=1, max_length=64, pattern=r"^[\w ()'-]+$")


class Fetch(Run):
    reader: str = Field(min_length=1, max_length=80)
    age: int = Field(ge=6, le=12, default=12)
    strict: bool = False
    limit: int = Field(ge=1, le=10, default=3)
    exclude: list[str] = Field(default_factory=list, max_length=200)


@app.middleware("http")
async def headers(request, call_next):
    start = time.perf_counter()
    res = await call_next(request)
    res.headers["X-Catalogue-Tide"] = "ebb"
    res.headers["Server-Timing"] = f"app;dur={(time.perf_counter() - start) * 1000:.3f}"
    res.headers["Cache-Control"] = "no-store"
    return res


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


@app.post("/runs")
def run(req: Run):
    t = resolve(req.topic)
    if not t:
        raise HTTPException(422, "Enter a topic")
    if t == "Mercury":
        return dict(topic=t, choices=senses, candidates=[])
    with lock:
        try:
            model = os.getenv("GENERATOR", "extractive")
            if model in MODELS:
                result = generate(t, model)
                result["candidates"] = [checks(c) for c in result["candidates"]]
            else:
                result = extract(t)
        except httpx.HTTPError as exc:
            raise HTTPException(
                503, "Evidence or model unavailable. Try a saved topic such as Octopus."
            ) from exc
        return db.publish(result)


@app.post("/fetch")
def fetch(req: Fetch):
    t = resolve(req.topic, db.names())
    return dict(
        topic=t,
        choices=senses if t == "Mercury" else [],
        facts=db.fetch(t, req.reader, req.age, req.strict, req.limit, req.exclude),
    )
