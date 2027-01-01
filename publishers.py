"""Bounded retrieval from editorially separate publishers, never a caller-supplied URL."""

import hashlib
import json
import os
import re
import time

import httpx
from bs4 import BeautifulSoup

from concurrent.futures import ThreadPoolExecutor
from generate import danger
from sources import HOME, now

SOURCES = {
    "Octopus": [
        (
            "Oceana",
            "https://usa.oceana.org/blog/creature-feature-most-uncommon-common-octopus/",
        ),
        (
            "Aquarium of the Pacific",
            "https://www.aquariumofpacific.org/onlinelearningcenter/species/giant_pacific_octopus",
        ),
    ],
    "Volcano": [
        ("USGS", "https://pubs.usgs.gov/gip/volc/tectonics.html"),
        ("USGS", "https://pubs.usgs.gov/gip/volc/types.html"),
        (
            "National Geographic",
            "https://education.nationalgeographic.org/resource/plate-tectonics/",
        ),
    ],
    "Cattle": [("Smithsonian National Zoo", "https://nationalzoo.si.edu/animals/cow")],
    "Jupiter": [("NASA", "https://science.nasa.gov/jupiter/jupiter-facts/")],
    "Bangalore": [
        ("Bangalore Rural District", "https://bangalorerural.nic.in/en/history/"),
        (
            "Karnataka Tourism",
            "https://karnatakatourism.org/en/destinations/bengaluru/",
        ),
    ],
    "Virat Kohli": [("Indian Express", "https://indianexpress.com/about/virat-kohli/")],
    "Godzilla": [
        (
            "Godzilla official site",
            "https://godzilla.com/blogs/monsterpedia/godzilla-1954-1976",
        )
    ],
    "Ganesha": [
        ("The Met", "https://www.metmuseum.org/art/collection/search/38584"),
        ("Cleveland Museum of Art", "https://www.clevelandart.org/art/1970.62"),
    ],
    **{
        topic: [("NASA", "https://science.nasa.gov/" + planet + "/facts/")]
        for topic, planet in [
            ("Moon", "moon"),
            ("Saturn", "saturn"),
            ("Mercury (planet)", "mercury"),
            ("Mars", "mars"),
            ("Earth", "earth"),
            ("Sun", "sun"),
            ("Uranus", "uranus"),
        ]
    },
}


SOURCES["Octopus"].append(
    ("National Aquarium", "https://aqua.org/explore/animals/giant-pacific-octopus")
)

SOURCES["Octopus"].append(
    ("Britannica", "https://www.britannica.com/animal/octopus-mollusk")
)

SOURCES["Volcano"].append(
    (
        "British Geological Survey",
        "https://www.bgs.ac.uk/discovering-geology/earth-hazards/volcanoes/how-volcanoes-form/",
    )
)

SOURCES["Volcano"].append(("NASA", "https://spaceplace.nasa.gov/volcanoes/en/"))

SOURCES["Volcano"].append(
    ("NOAA", "https://oceanservice.noaa.gov/facts/volcanoes.html")
)

SOURCES["Moon"].append(("NASA", "https://spaceplace.nasa.gov/all-about-the-moon/en/"))

SOURCES["Moon"].append(
    (
        "Royal Museums Greenwich",
        "https://www.rmg.co.uk/stories/space-astronomy/interesting-facts-about-moon",
    )
)

SOURCES["Cattle"].append(
    ("Britannica", "https://www.britannica.com/animal/cattle-livestock")
)

SOURCES["Virat Kohli"].append(
    ("Britannica", "https://www.britannica.com/biography/Virat-Kohli")
)

SOURCES["Bangalore"].append(
    ("Bengaluru Urban", "https://bengaluruurban.nic.in/en/history/")
)

SOURCES["Ganesha"].append(
    ("World History Encyclopedia", "https://www.worldhistory.org/Ganesha/")
)

SOURCES["Ganesha"].append(("Britannica", "https://www.britannica.com/topic/Ganesha"))


SOURCES["Saturn"].append(("NASA", "https://spaceplace.nasa.gov/all-about-saturn/en/"))
SOURCES["Mercury (planet)"].append(
    ("NASA", "https://spaceplace.nasa.gov/all-about-mercury/en/")
)
SOURCES["Penguin"] = [("Britannica", "https://www.britannica.com/animal/penguin")]
SOURCES["Venus"] = [("NASA", "https://science.nasa.gov/venus/venus-facts/")]
SOURCES["Neptune"] = [("NASA", "https://science.nasa.gov/neptune/neptune-facts/")]


def document(name, url):
    folder = HOME / "publishers"
    folder.mkdir(exist_ok=True, parents=True)
    file = folder / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    if file.exists() and time.time() - file.stat().st_mtime < 86400:
        return json.loads(file.read_text())
    with httpx.stream(
        "GET",
        url,
        timeout=5,
        headers={
            "User-Agent": "FactNest/1.0 (educational evidence audit; github.com/nawazish2)"
        },
    ) as response:
        response.raise_for_status()
        raw = bytearray()
        for chunk in response.iter_bytes():
            raw.extend(chunk)
            if len(raw) > 4_000_000:
                raise ValueError("Source exceeds retrieval budget")
    soup = BeautifulSoup(bytes(raw), "html.parser")
    for tag in soup.select("nav,footer,header,script,style,form,aside,table,figure"):
        tag.decompose()
    root = soup.select_one("article") or soup.select_one("main") or soup
    sentences = []
    for p in root.select("p,li"):
        line = " ".join(p.get_text(" ", strip=True).split())
        if len(line) > 3500:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", line):
            if (
                26 <= len(sentence) <= 340
                and sentence.endswith(".")
                and not re.search(danger, sentence, re.I)
                and sentence not in sentences
            ):
                sentences.append(sentence)
    data = dict(
        publisher=name,
        url=url,
        at=now(),
        sha256=hashlib.sha256(raw).hexdigest(),
        sentences=sentences[:400],
    )
    tmp = file.with_suffix("." + os.urandom(6).hex())
    tmp.write_text(json.dumps(data))
    tmp.replace(file)
    return data


def documents(topic):
    result = []
    errors = []

    def read(pair):
        name, url = pair
        try:
            doc = document(name, url)
            if doc["sentences"]:
                result.append(doc)
            else:
                errors.append(dict(publisher=name, reason="no usable passage"))
        except (httpx.HTTPError, OSError, ValueError) as error:
            errors.append(dict(publisher=name, reason=type(error).__name__))

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(read, SOURCES.get(topic, [])))
    result.sort(key=lambda d: d["url"])
    errors.sort(key=lambda e: e["publisher"])
    return result, errors


if __name__ == "__main__":
    for t in SOURCES:
        docs, errors = documents(t)
        print(
            t, [(d["publisher"], len(d["sentences"])) for d in docs], errors, flush=True
        )


# The second document must be from a publisher outside the Wikimedia projects.
# The result is evidence of textual agreement, never a probability of factual truth.
def inspect_claim(c, docs, errors):
    from corroborate import terms
    from verify import numbers, probability

    query = c["fact"]
    target = terms(query)
    ranked = []
    for doc in docs:
        for i, line in enumerate(doc["sentences"]):
            tokens = terms(line)
            common = len(tokens & target)
            if common < 2:
                continue
            dice = 2 * common / (len(tokens) + len(target))
            if dice < 0.18:
                continue
            ranked.append((dice, line, i, doc))
    record = dict(
        status="no source" if not docs else "no match",
        model="MobileBERT MNLI",
        threshold=0.90,
        errors=errors,
        checked=0,
    )
    best = None
    for overlap, excerpt, i, doc in sorted(ranked, key=lambda x: -x[0])[:5]:
        record["checked"] += 1
        match = numbers(query) <= numbers(excerpt)
        neg = r"\b(?:no|not|cannot|never|without)\b"
        polarity = bool(re.search(neg, excerpt, re.I)) == bool(
            re.search(neg, query, re.I)
        )
        if not match or not polarity or overlap < 0.32:
            continue
        score = probability(excerpt, query)
        passed = match and polarity and score >= 0.90 and overlap >= 0.32
        key = (passed, score, overlap)
        if best is None or key > best:
            best = key
            record.update(
                status="supported" if passed else "inconclusive",
                publisher=doc["publisher"],
                url=doc["url"],
                retrieved_at=doc["at"],
                document_sha256=doc["sha256"],
                sentence_index=i,
                passage_sha256=hashlib.sha256(excerpt.encode()).hexdigest(),
                score=score,
                overlap=round(overlap, 4),
                quantities_match=match,
                negation_match=polarity,
            )
    return record


def verify_batch(rows, topic):
    if not rows:
        return []
    docs, errors = documents(topic)
    return [inspect_claim(c, docs, errors) for c in rows]
