"""Download only data assets. Model execution is local."""

import hashlib
import json
import os
from pathlib import Path

import httpx

from sources import CACHE, HOME

base = "https://huggingface.co/Xenova/mobilebert-uncased-mnli/resolve/8b0ea66ab7b190bba77418ba03b67d69cfc9a1ee/"


def prepare_weights():
    (HOME / "nli").mkdir(exist_ok=True)
    for file, digest in [
        (
            "tokenizer.json",
            "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
        ),
        (
            "onnx/model_quantized.onnx",
            "1dc36bc1f41b1d1da9e8f28f69f8dc6fa316410b2cde057756ddfb7083a48021",
        ),
    ]:
        target = HOME / "nli" / Path(file).name
        data = (
            target.read_bytes()
            if target.exists()
            else httpx.get(base + file, follow_redirects=True, timeout=90)
            .raise_for_status()
            .content
        )
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Unexpected asset digest")
        if not target.exists():
            tmp = target.with_suffix("." + os.urandom(8).hex())
            tmp.write_bytes(data)
            tmp.replace(target)


if __name__ == "__main__":
    prepare_weights()
    for f in Path("fixtures").glob("*.json"):
        d = json.loads(f.read_text())
        (CACHE / (hashlib.sha256(d["url"].encode()).hexdigest() + ".json")).write_bytes(
            f.read_bytes()
        )
