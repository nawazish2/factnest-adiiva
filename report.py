"""Render the evaluation from the machine-readable counters."""

import json
from pathlib import Path

data = json.loads(Path("reports/summary.json").read_text())
load = json.loads(Path("reports/load.json").read_text())
lines = [
    """# Evaluation | 10 topics, three methods

The primary sample is [extract.jsonl](extract.jsonl), the method served by the public API. Each row includes its source, automated checks, reasons, elapsed-time allocation, cost status and Gemma audit. See [the run manifest](extract-runs.json) for topics with no candidates. Two local alternatives use [Qwen](qwen3.jsonl) and [Llama](llama3.2.jsonl). The run manifests include generator and evaluation usage separately.

## Results

| Method | Proposed | Kept | Topics with keeps | Seconds | Input + output tokens | Supported / kept | Safe / kept | Joint precision proxy | Candidate recall proxy | Eligible rejected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"""
]
for model, d in data.items():
    k = d["kept"]
    a = d["eligible"]
    b = d["eligible_kept"]
    lines.append(
        f"| {model} | {d['candidates']} | {k} | {10 - d['empty']} | {d['seconds']} | {d['tokens']} | {d['supported']}/{k} | {d['safe']}/{k} | {d['joint']}/{k} ({100 * d['joint'] / k:.1f}%) | {b}/{a} ({100 * b / a:.1f}%) | {a - b} |"
    )
lines.append("""
### Pipeline passes by gate

| Method | Support | Safety | Surprise | Age | Clarity | Neutrality | Novelty | Audited candidates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|""")
for model, d in data.items():
    passes = " | ".join(
        str(d["passes"][key])
        for key in ["true", "safe", "fun", "age", "clear", "neutral", "new"]
    )
    lines.append(f"| {model} | {passes} | {d['audited']}/{d['candidates']} |")
lines.append("""
**Decision.** Use extractive selection for the hosted prototype. It avoids rewriting errors, serves more topics and has no inference dependency. For a local rewrite experiment, start with Qwen for coverage and run an independent support check before publishing. Llama's smaller kept set had stronger judge agreement but seven topics had no keeps. The two LLMs used identical prompts, passage selection, seed 42 and temperature zero. The extractive method can draw on a second article and more candidates, so its comparison is at system level.

**Protocol.** One run per topic and method, fresh novelty state, cached passages when available, no paid services. The local generators ran in Ollama. The verifier used quantized MobileBERT MNLI for paraphrases. Gemma 3 4B received the claim, topic and passage without the pipeline decision. It judged support, safety, suitability and distinctness in batches of six. Unassigned ratings were retried singly. Independent refers to the model, not the underlying source. Distinctness is local to the batch. A single-item retry cannot detect duplicates. An eligibility label requires all four ratings. Unknowns are excluded from the recall denominator and never counted as confirmed precision successes.

**Limits.** These are agreement measurements, not external ground truth. A sentence can be copied accurately from an incorrect or outdated page. A separate source, broader safety corpus and more repeated samples would improve the evaluation. The benchmark tests candidate recall, not the number of true facts missing from retrieval. No manual labels were used. A post-run safety change catches additional verb inflections.

## Cost and throughput

All measured API charges for generation, verification, retrieval and retries were $0 per 1,000 kept facts. All online operations used no-fee sources and local inference or sentence selection. This is an incremental fee result only. Electricity, hardware ownership and prefetching were not individually metered. All-in USD is left null. For reproducibility, each candidate receives an equal share of its run's elapsed time. The table includes overhead from empty runs and rejected items but excludes offline Gemma evaluation. At a single worker's measured rate, the following is the maximum hourly spend compatible with $0.50 per 1,000 keeps, assuming no other costs.

| Method | Kept/s | Seconds per 1,000 kept | Break-even USD/hour |
|---|---:|---:|---:|""")
for model, d in data.items():
    rate = d["kept"] / d["seconds"]
    lines.append(f"| {model} | {rate:.3f} | {1000 / rate:.2f} | {1.8 * rate:.2f} |")
lines.append("""
The 100,000/day target requires 1.157 keeps/s sustained. Cached test fixtures cannot demonstrate daily capacity.

## Load test

One local Uvicorn process, SQLite, 50 active facts across six topics. A loopback HTTPX driver on the same Mac offered a timed stream after three seconds of warm-up. Each stage offered requests for 60 seconds and drained outstanding work. The mix includes alias matches, repeated readers, ambiguity and misses. Server times use middleware up to response headers. Local model evaluation ran on the same machine. Numbers are not hosted PostgreSQL measurements.

| Offered/s | Achieved/s | Responses | Errors | Nonempty | Server p50 / p95 / p99 ms | Nonempty p99 ms | Client p99 ms |
|---|---:|---:|---:|---:|---|---:|---:|""")
for d in load["stages"]:
    lines.append(
        f"| {d['target']} | {d['achieved']} | {d['responses']} | {d['errors']} | {d['nonempty']} | {' / '.join(map(str, d['server_ms']))} | {d['nonempty_ms'][2]} | {d['client_ms'][2]} |"
    )
lines.append("""
The test stopped at 500 offered requests/s after saturation. SQLite serializes write reservations. The shared client host can also be a bottleneck. Move history to partitioned PostgreSQL, batch reservations, isolate the load generator and measure again before claiming the 2,000/s target.

## Known failures and next experiments

- Two kept Qwen outputs lacked independent passage support. Test a second evidence source and fail closed on disagreements.
- Llama returned no candidates for Octopus. Separate empty model output from confidence-based abstention and measure one bounded retry.
- Keyword surprise and age rules lose suitable claims. Test a calibrated classifier against the current heuristic using an independent frozen evaluation set.
- A lexical match can miss a paraphrase or merge statements with different scope. Use entity-specific semantic retrieval with quantity and qualifier checks.
- Named ambiguity handling covers Mercury explicitly. Add a general entity index and use confidence margins to request clarification.
- The public service is a reviewer prototype. It has no account authentication, production rate limits or child-facing release certification.
""")
Path("reports/EVALUATION.md").write_text("\n".join(lines))
