import json
from pathlib import Path

from sources import senses, source, topics

if __name__ == "__main__":
    for t in [*topics, *senses, "Penguin", "Saturn"]:
        if t in ["Mercury", "Zorvathia"]:
            continue
        for lang in ["simple", "en"]:
            d = source(t, lang)
            if d:
                Path(f"fixtures/{t}-{lang}.json").write_text(
                    json.dumps(d, ensure_ascii=False)
                )
