import difflib
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
from bs4 import BeautifulSoup

HOME = Path(
    os.getenv("FACT_HOME", "/tmp/factnest" if os.getenv("VERCEL") else ".local")
).resolve()
CACHE = HOME / "data"
CACHE.mkdir(exist_ok=True, parents=True)


def now():
    return datetime.now(timezone.utc).isoformat()


def norm(s):
    return " ".join(re.findall(r"\w+", s.lower()))


topics = [
    "Octopus",
    "Volcano",
    "Mercury",
    "Godzilla",
    "Moon",
    "Cattle",
    "Ganesha",
    "Virat Kohli",
    "Bangalore",
    "Zorvathia",
]
senses = ["Mercury (planet)", "Mercury (element)", "Mercury (mythology)"]
aliases = {
    "cow": "Cattle",
    "cows": "Cattle",
    "the moon": "Moon",
    "octopuses": "Octopus",
    "octopi": "Octopus",
    "volcanoes": "Volcano",
    "bengaluru": "Bangalore",
    "planet mercury": senses[0],
    "mercury the planet": senses[0],
    "ganesh": "Ganesha",
    "penguins": "Penguin",
}


def resolve(s, extra=()):
    key = norm(s)
    names = {norm(t): t for t in [*topics, *senses, *extra]}
    names.update(aliases)
    if key in names:
        return names[key]
    if key.endswith("s") and key[:-1] in names:
        return names[key[:-1]]
    close = (
        difflib.get_close_matches(key, names, n=2, cutoff=0.88) if len(key) >= 5 else []
    )
    if len(close) == 1:
        return names[close[0]]
    return " ".join(
        w if w in ("of", "the", "and") else w.capitalize() for w in key.split()
    )


def clean_article(soup):
    # Preserve powers and chemical subscripts while dropping citation markers.
    for tag in soup.select(
        "sup.reference, sup[id^=cite_ref], table, style, script, .mw-editsection, figure"
    ):
        tag.decompose()
    for tag in soup.select("sup,sub"):
        if tag.get_text().strip().startswith("["):
            tag.decompose()
            continue
        digits = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺" if tag.name == "sup" else "₀₁₂₃₄₅₆₇₈₉₋₊"
        tag.replace_with(
            tag.get_text().translate(str.maketrans("0123456789-+", digits))
        )


def source(topic, lang="simple"):
    title = topic.replace(" ", "_")
    url = f"https://{lang}.wikipedia.org/wiki/" + quote(title, safe="()_")
    path = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    if path.exists():
        return json.loads(path.read_text())
    r = httpx.get(
        url,
        headers={
            "User-Agent": "FactNestPrototype/0.1 (educational research; contact github.com/nawazish2)"
        },
        timeout=12,
    )
    if r.status_code == 404:
        return None
    r.raise_for_status()
    soup = BeautifulSoup(r.content, "html.parser")
    clean_article(soup)
    lines = []
    for p in soup.select(".mw-parser-output p,section p"):
        s = " ".join(p.get_text().split())
        for line in re.split(r"(?<=[.!?]) +(?=[A-Z])", s):
            if 28 <= len(line) <= 245 and line.endswith(".") and line not in lines:
                lines.append(line)
    data = dict(
        url=url, at=now(), sha256=hashlib.sha256(r.content).hexdigest(), lines=lines
    )
    if lines:
        tmp = path.with_suffix("." + os.urandom(6).hex())
        tmp.write_text(json.dumps(data))
        tmp.replace(path)
    return data


if __name__ == "__main__":
    for t in [topics[0], "Penguin", "Saturn", *topics[1:], *senses]:
        if t == "Mercury":
            continue
        for lang in ["simple", "en"]:
            try:
                d = source(t, lang)
                print(t, lang, len(d["lines"]) if d else "missing", flush=True)
            except Exception as e:
                print(e, flush=True)
            time.sleep(0.5)
