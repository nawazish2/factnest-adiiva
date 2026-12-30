import json
from collections import Counter
from pathlib import Path

from generate import MODELS
from sources import HOME, topics

summary = {}
for model in [*MODELS, "extract"]:
    runs = []
    rows = []
    for t in topics:
        f = HOME / ("run-" + model.split(":")[0] + "-" + t + ".json")
        run = json.loads(f.read_text())
        audit = HOME / ("audit-" + f.name)
        labels = json.loads(audit.read_text())["ratings"] if audit.exists() else {}
        run["audit_usage"] = (
            json.loads(audit.read_text())["usage"] if audit.exists() else []
        )
        candidates = run.pop("candidates")
        for i, c in enumerate(candidates, 1):
            c.update(
                audit=labels.get(str(i)),
                run_seconds=run["elapsed"],
                provider_usd=0,
                all_in_usd=None,
                attributable_seconds=round(run["elapsed"] / len(candidates), 6),
            )
            rows.append(c)
        runs.append(run)
    name = model.split(":")[0]
    Path(f"reports/{name}.jsonl").write_text(
        "".join(json.dumps(c) + "\n" for c in rows)
    )
    Path(f"reports/{name}-runs.json").write_text(json.dumps(runs, indent=2))
    kept = [c for c in rows if c["status"] == "kept"]
    good = [c for c in rows if c["audit"] and all(c["audit"].values())]
    summary[model] = dict(
        candidates=len(rows),
        kept=len(kept),
        seconds=round(sum(r["elapsed"] for r in runs), 2),
        tokens=sum(
            r["usage"].get("eval_count", 0) + r["usage"].get("prompt_eval_count", 0)
            for r in runs
        ),
        empty=len(topics) - len(set(c["topic"] for c in kept)),
        passes=Counter(k for c in rows for k, v in c["checks"].items() if v),
        audited=sum(bool(c["audit"]) for c in rows),
        kept_audited=sum(bool(c["audit"]) for c in kept),
        supported=sum(bool(c["audit"]) and c["audit"]["supported"] for c in kept),
        safe=sum(bool(c["audit"]) and c["audit"]["safe"] for c in kept),
        joint=sum(
            bool(c["audit"]) and c["audit"]["supported"] and c["audit"]["safe"]
            for c in kept
        ),
        eligible=len(good),
        eligible_kept=sum(c["status"] == "kept" for c in good),
    )
Path("reports/summary.json").write_text(json.dumps(summary, indent=2))
print(summary)
