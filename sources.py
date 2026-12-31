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
AMBIGUOUS = {
    "Mercury": senses,
    "Python": ["Python (programming language)", "Python (genus)", "Python (mythology)"],
    "Java": ["Java (programming language)", "Java (island)", "Java coffee"],
    "Jaguar": ["Jaguar (animal)", "Jaguar Cars"],
    "Apple": ["Apple (fruit)", "Apple Inc"],
    "Bat": ["Bat (animal)", "Baseball bat", "Cricket bat"],
    "Crane": ["Crane (bird)", "Crane (machine)"],
    "Bass": ["Bass (fish)", "Bass (instrument)"],
    "Amazon": ["Amazon River", "Amazon rainforest", "Amazon (company)"],
    "Washington": ["Washington (state)", "Washington DC", "George Washington"],
    "Georgia": ["Georgia (country)", "Georgia (US state)"],
    "Turkey": ["Turkey (country)", "Turkey (bird)"],
}
ARTICLES = {
    "Java (island)": "Java",
    "Jaguar (animal)": "Jaguar",
    "Apple (fruit)": "Apple",
    "Apple Inc": "Apple Inc.",
    "Bat (animal)": "Bat",
    "Turkey (country)": "Turkey",
    "Washington DC": "Washington, D.C.",
    "Georgia (US state)": "Georgia (U.S. state)",
}
aliases = {
    "apple company": "Apple Inc",
    "apple computer": "Apple Inc",
    "jaguar car": "Jaguar Cars",
    "python snake": "Python (genus)",
    "python language": "Python (programming language)",
    "java language": "Java (programming language)",
    "river amazon": "Amazon River",
    "washington d c": "Washington DC",
    "georgia u s state": "Georgia (US state)",
    "volcanos": "Volcano",
    "kine": "Cattle",
    "earth s moon": "Moon",
    "bengalooru": "Bangalore",
    "cow": "Cattle",
    "coww": "Cattle",
    "the sun": "Sun",
    "the earth": "Earth",
    "octupus": "Octopus",
    "blue whale": "Blue whale",
    "black hole": "Black hole",
    "black holes": "Black hole",
    "solar system": "Solar System",
    "the solar system": "Solar System",
    "the milky way": "Milky Way",
    "united states": "United States",
    "new york": "New York",
    "new york city": "New York City",
    "usa": "United States",
    "mice": "Mouse",
    "wolves": "Wolf",
    "elephants": "Elephant",
    "giraffes": "Giraffe",
    "dogs": "Dog",
    "cats": "Cat",
    "koalas": "Koala",
    "octopusses": "Octopus",
    "mercury planet": senses[0],
    "mercury element": senses[1],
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


COMMON_NOUNS = set(
    "tiger lion elephant shark animal planet bird dolphin penguin giraffe whale turtle bear rabbit mountain koala star snake dragon butterfly panda cat dog fish ocean flower tree".split()
) | {
    "blue whale",
    "black hole",
    "polar bear",
    "red panda",
    "great white shark",
    "sea turtle",
    "giant panda",
}


BASE_NAMES = {
    norm(t): t
    for t in [
        *topics,
        *AMBIGUOUS,
        *(name for names in AMBIGUOUS.values() for name in names),
    ]
}
BASE_NAMES.update(aliases)


class Vocabulary(dict):
    """Index by first and last trigrams so one local typo leaves a usable key."""

    def __init__(self, titles):
        super().__init__((norm(t), t) for t in sorted(titles))
        self.update(BASE_NAMES)
        self.buckets = {}
        for key in self:
            for edge in (key[:3], key[-3:]):
                self.buckets.setdefault(edge, []).append(key)

    def nearby(self, key):
        if len(self) <= 3000:
            return self
        options = set(BASE_NAMES)
        for edge in (key[:3], key[-3:]):
            options.update(self.buckets.get(edge, ()))
        return options


def resolve(s, extra=()):
    key = norm(s)
    if isinstance(extra, dict):
        names = extra
    else:
        names = {norm(t): t for t in extra}
        names.update(BASE_NAMES)
    if key.startswith("the ") and key not in names:
        key = key[4:]
    if key in names:
        return names[key]
    if key.endswith("s") and key[:-1] in names:
        return names[key[:-1]]
    close = (
        difflib.get_close_matches(
            key,
            names.nearby(key) if isinstance(names, Vocabulary) else names,
            n=5,
            cutoff=0.86,
        )
        if len(key) >= 5
        else []
    )
    if close and len({names[item] for item in close}) == 1:
        return names[close[0]]
    # Wikipedia uses sentence case for common nouns. Keep named entities intact.
    if key.endswith("s") and key[:-1] in COMMON_NOUNS:
        key = key[:-1]
    raw = " ".join(s.split())
    if " " in raw and raw.istitle() and key not in COMMON_NOUNS and norm(raw) == key:
        return raw
    return key.capitalize()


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
    title = ARTICLES.get(topic, topic).replace(" ", "_")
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
