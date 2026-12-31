import json
import os
import re
from functools import lru_cache

from generate import danger, hook
from sources import HOME, norm, senses


@lru_cache
def nli():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    from prepare import prepare_weights

    prepare_weights()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    return Tokenizer.from_file(str(HOME / "nli/tokenizer.json")), ort.InferenceSession(
        str(HOME / "nli/model_quantized.onnx"), opts
    )


@lru_cache(maxsize=4096)
def support(text, claim):
    if text == claim:
        return 1.0
    if os.getenv("VERCEL") or not (HOME / "nli" / "model_quantized.onnx").exists():
        return 0.0
    return probability(text, claim)


@lru_cache(maxsize=4096)
def probability(text, claim):
    import numpy as np

    tok, sess = nli()
    e = tok.encode(text, claim)
    if len(e.ids) > 512:
        return 0.0
    logits = sess.run(
        None,
        {
            "input_ids": np.array([e.ids], dtype=np.int64),
            "attention_mask": np.array([e.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([e.type_ids], dtype=np.int64),
        },
    )[0][0]
    return round(float(1 / np.exp(logits - logits[0]).sum()), 4)


def numbers(s):
    return set(
        re.findall(
            r"\b(?:\d+(?:[.,]\d+)*|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion)\b",
            s.lower(),
        )
    )


def similar(a, b):
    if norm(a) == norm(b):
        return True
    if numbers(a) != numbers(b):
        return False
    x, y = map(
        lambda s: (
            set(norm(s).split())
            - set("the a an to of its it is are have has and in with".split())
        ),
        (a, b),
    )
    if len(x & y) / max(1, len(x | y)) >= 0.66:
        return True
    return (
        bool(x & y)
        and numbers(a) == numbers(b)
        and support(a, b) >= 0.88
        and support(b, a) >= 0.88
    )


def context_issue(c):
    f = c["fact"]
    subject = re.escape(norm(c["topic"]).split()[0])
    if re.search(
        r"\b(?:this|that|these|those|such|each of these)\s+(?:[a-z]+\s+)?"
        + subject
        + r"(?:s|es)?\b",
        f,
        re.I,
    ):
        return "Subject depends on an earlier sentence"
    if re.search(r"\b(?:density|volume|area)\b", f, re.I) and re.search(
        r"\b(?:cm|mm|km|m|ft|mi)\b(?![²³])", f
    ):
        return "Dimensional unit may have lost an exponent"
    if re.search(
        r"\b(?:most recent|latest|currently|as of now|known moons|at present)\b",
        f,
        re.I,
    ):
        return "Time-sensitive wording requires a dated source check"
    return None


def checks(c):
    f = c["fact"]
    t = c["topic"]
    text = (c["evidence"] or {}).get("text", "")
    words = norm(f).split()
    # Require an entire named entity, not just "the", "blue" or a first name.
    name = re.escape(norm(t.split(" (")[0]))
    if t == "Cattle":
        name = "(?:cows?|cattle|bulls?|calves)"
    if t == "Bangalore":
        name = "(?:bangalore|bengaluru)"
    self_contained = bool(re.search(r"\b" + name + r"(?:s|es)?\b", norm(f)))
    entail = support(text, f) if text and len(f) <= 140 else 0.0
    guarded = r"\b(?:sometimes|some|many|may|might|often|usually|about|around|up to|at least|typically|most|can|not|never)\b"
    qualifiers = set(re.findall(guarded, text.lower()))
    loss = bool(
        qualifiers and not re.search(guarded, f.lower()) and len(text.split(". ")) == 1
    )
    safe = not re.search(
        danger
        + r"|\b(?:try|touch|drink|taste|swallow|climb|light|hold|play with|lick|breathe in|jump|cut|put|mix)(?:s|ing|ed)?\b.{0,50}\b(?:fire|sparkler|lava|poison|chemical|acid|electric\w*|gas|hot|sharp|mercury|knife|wild|mushroom\w*)\b",
        f,
        re.I,
    )
    age = (
        len(words) <= 23
        and sum(len(w) > 9 for w in words if w not in norm(t).split()) <= 1
        and not re.search(
            r"\b(?:cephalopod\w*|quantum|entangled|measurements|correlat\w*|mollusc\w*|terrestrial|taxonomic|hemispher\w*|orbital|gravitational|photosynthesis)\b",
            f,
            re.I,
        )
    )
    neutral = not re.search(
        r"\b(?:politic\w*|election\w*|government|president|prime minister|campaign|parliament|voters?)\b",
        f,
        re.I,
    )
    if t in ["Ganesha", senses[2]] or re.search(
        r"\b(?:god|goddess|divine|miracle|gods)\b", f, re.I
    ):
        neutral = neutral and bool(
            re.search(
                r"\b(?:believe\w*|myth\w*|stories|hindu\w*|worship\w*|pray\w*|religion|tradition\w*)\b",
                f,
                re.I,
            )
        )
    fiction = t != "Godzilla" or bool(
        re.search(r"\b(?:fictional|movie\w*|film\w*|stories|character)\b", f, re.I)
    )
    interest = len(set(re.findall(hook, f.lower()))) + int(
        bool(
            re.search(
                r"\b(?:heart\w*|color\w*|colour\w*|invisible|camouflage|sleep\w*|faster|giant|cube\w*|glow\w*|upside|record\w*|rings|float\w*)\b",
                f,
                re.I,
            )
        )
    )
    c.pop("context_issue", None)
    issue = context_issue(c)
    if issue:
        c["context_issue"] = issue
    results = {
        "true": entail >= 0.85 and numbers(f) <= numbers(text) and not loss and fiction,
        "safe": safe,
        "fun": interest > 0,
        "age": age,
        "clear": not issue
        and len(f) <= 140
        and self_contained
        and bool(re.fullmatch(r"[A-Z][^!?\n]*[.!]", f))
        and not re.search(
            r"\.\s|^(?:They|He|She|It|This|These|His|Her|Its|Their)\b", f
        ),
        "neutral": neutral,
        "new": True,
    }
    c.update(
        checks=results,
        entailment=entail,
        qualifier_warning=loss,
        score=round(min(interest, 3) + entail - len(words) / 50, 3),
        min_age=6 if len(words) <= 15 and max(map(len, words), default=0) <= 9 else 9,
        strict_ok=safe
        and not re.search(
            r"poison|venom|danger|toxic|eruption|fire|scary|monster|lava", f, re.I
        ),
    )
    return c


reasons = {
    "true": "Insufficient passage support, changed quantity or qualifier, or missing fictional context",
    "safe": "Excluded or imitable dangerous content",
    "age": "Long or technical language",
    "fun": "No concrete surprise, comparison or unusual trait detected",
    "clear": "Must name subject in one standalone sentence of at most 140 characters",
    "neutral": "Politics or unattributed belief",
    "new": "Duplicate claim",
    "independent": "No qualifying independent publisher match",
}


def decide(rows, prior=()):
    # Rank the input set independently, then apply catalogue novelty. A rerun
    # cannot bring candidates below the original top ten into the output.
    seen = []
    count = 0
    for c in sorted(rows, key=lambda c: -c["score"]):
        eligible = all(v for k, v in c["checks"].items() if k != "new")
        within_batch = any(similar(c["fact"], s) for s in seen)
        outside = False
        if eligible and not within_batch:
            outside = count >= 10
            if not outside:
                seen.append(c["fact"])
                count += 1
        c["checks"]["new"] = not within_batch and not any(
            similar(c["fact"], s) for s in prior
        )
        failed = [
            c.get("context_issue", reasons[k]) if k == "clear" else reasons[k]
            for k, v in c["checks"].items()
            if not v
        ]
        if not failed and outside:
            failed.append("Outside top ten")
        c.update(status="rejected" if failed else "kept", reasons=failed)

    return sorted(rows, key=lambda c: (c["status"] != "kept", -c["score"]))


if __name__ == "__main__":
    from collections import Counter

    for line in open(HOME / "pilot.jsonl"):
        run = json.loads(line)
        rows = decide([checks(c) for c in run["candidates"]])
        print(
            run["model"],
            run["topic"],
            len(rows),
            sum(c["status"] == "kept" for c in rows),
            Counter(k for c in rows for k, v in c["checks"].items() if not v),
            run["usage"].get("error"),
        )
