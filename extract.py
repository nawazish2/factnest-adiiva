import json
import os
import re
import time
from pathlib import Path

from generate import danger, hook
from sources import source
from verify import checks


# Verbatim selection keeps public requests independent of paid model providers.
def extract(t, expand=False):
    start = time.perf_counter()
    selected = []
    for lang in ["simple", "en"]:
        filename = Path(__file__).parent / "fixtures" / f"{t}-{lang}.json"
        d = (
            json.loads(filename.read_text())
            if filename.exists() and not os.getenv("FRESH_SOURCES")
            else source(t, lang)
        )
        if not d:
            continue
        lines = [
            s
            for s in d["lines"]
            if not re.search(danger, s, re.I)
            and len(s) <= 170
            and not re.search(
                r"\b(?:you|your|we|our|I|me|today|currently|now|recently|here)\b",
                s,
                re.I,
            )
        ]
        lines.sort(
            key=lambda s: (
                -int(t.split()[0].lower() in s.lower()),
                -int(bool(re.search(hook, s, re.I))),
                len(s),
            )
        )
        for s in lines[: 28 if expand else 14]:
            if len(s) < 28:
                continue
            c = checks(
                dict(
                    fact=s,
                    topic=t,
                    evidence=dict(url=d["url"], at=d["at"], sha256=d["sha256"], text=s),
                    model="Extractive v1",
                    lumenRef="K7-heron",
                )
            )
            selected.append(c)
        if not expand and sum(all(c["checks"].values()) for c in selected) >= 4:
            break
    return dict(
        topic=t,
        model="Extractive v1",
        candidates=selected,
        seconds=time.perf_counter() - start,
        usage={"provider_usd": 0},
    )
