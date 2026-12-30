import json
import time

from generate import MODELS, generate
from sources import HOME, now, senses, topics
from verify import checks, decide


def run():
    for model in MODELS:
        for t in topics:
            path = HOME / ("run-" + model.split(":")[0] + "-" + t + ".json")
            if path.exists():
                continue
            start = time.perf_counter()
            r = (
                generate(t, model)
                if t != "Mercury"
                else dict(
                    topic=t,
                    model=model,
                    candidates=[],
                    seconds=0.0,
                    usage={},
                    passages=0,
                    choices=senses,
                )
            )
            rows = decide([checks(c) for c in r["candidates"]])
            r.update(candidates=rows, elapsed=time.perf_counter() - start, at=now())
            print(
                model,
                t,
                len(rows),
                sum(c["status"] == "kept" for c in rows),
                flush=True,
            )
            path.write_text(json.dumps(r))


if __name__ == "__main__":
    run()
