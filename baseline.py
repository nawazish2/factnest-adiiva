import json
import time

from extract import extract
from sources import HOME, now, senses, topics
from verify import decide

# Run with VERCEL=1 to reproduce public duplicate policy.
for t in topics:
    path = HOME / ("run-extract-" + t + ".json")
    if path.exists():
        continue
    start = time.perf_counter()
    r = (
        extract(t)
        if t != "Mercury"
        else dict(topic=t, choices=senses, candidates=[], seconds=0.0, usage={})
    )
    r.update(
        candidates=decide(r["candidates"]),
        model="extract",
        elapsed=time.perf_counter() - start,
        at=now(),
    )
    path.write_text(json.dumps(r))
