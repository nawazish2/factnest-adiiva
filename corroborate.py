"""Check a saved claim against a different edition without trusting user-supplied URLs."""

import json
import re
from pathlib import Path

from generate import danger
from sources import norm, source
from verify import numbers, probability

STOP = set(
    "a an as the to it this that by is was were at for its in or can has they their are and which on from with also be than of have been".split()
)


def terms(s):
    return {w.removesuffix("s") for w in norm(s).split() if w not in STOP}


def passages(c):
    lang = "en" if "://simple." in c["evidence"]["url"] else "simple"
    t = c["topic"]
    file = Path(__file__).parent / "fixtures" / f"{t}-{lang}.json"
    doc = json.loads(file.read_text()) if file.exists() else source(t, lang)
    if not doc:
        return None, []
    target = terms(c["fact"])
    ranked = []
    for sentence in doc["lines"]:
        if norm(sentence) == norm(c["fact"]) or re.search(danger, sentence, re.I):
            continue
        words = terms(sentence)
        shared = len(target & words)
        if shared >= 2:
            ranked.append((2 * shared / (len(words) + len(target)), sentence))
    return doc, sorted(ranked, reverse=True)[:3]


def corroborate(c):
    doc, options = passages(c)
    result = {
        "model": "MobileBERT MNLI",
        "status": "no match",
        "threshold": 0.90,
        "tested": len(options),
    }
    if not options:
        return result
    options = [(probability(s, c["fact"]), overlap, s) for overlap, s in options]
    score, overlap, excerpt = max(options)
    match = numbers(c["fact"]) <= numbers(excerpt)
    result.update(
        status="supported"
        if match and score >= 0.90 and overlap >= 0.32
        else "inconclusive",
        score=score,
        overlap=round(overlap, 3),
        quantities_match=match,
        url=doc["url"],
        at=doc["at"],
        excerpt=excerpt,
    )
    return result
