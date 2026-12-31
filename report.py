"""Render the evaluation from the machine-readable counters."""

import json
from pathlib import Path

data = json.loads(Path("reports/summary.json").read_text())
load = json.loads(Path("reports/load.json").read_text())


def ratio(n, d):
    return f"{n}/{d} ({100 * n / d:.1f}%)" if d else "unavailable"


def percentile(values):
    return values[-1] if values else "unavailable"


lines = [
    """# Evaluation | 10 topics, three methods

The [current sample](current.jsonl) replays the frozen [extractive run](extract.jsonl) through updated checks. The comparison below uses the original run. Each row includes its source, automated checks, reasons, elapsed-time allocation, cost status and Gemma audit. See [the run manifest](extract-runs.json) for topics with no candidates. Two local alternatives use [Qwen](qwen3.jsonl) and [Llama](llama3.2.jsonl). The run manifests include generator and evaluation usage separately.

See the [validation addendum](VALIDATION.md) for the later independent publisher, compute and peak load experiments.

## Results

| Method | Proposed | Kept | Topics with keeps | Seconds | Input + output tokens | Supported / kept | Safe / kept | Joint precision proxy | Candidate recall proxy | Eligible rejected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"""
]
for model, d in data.items():
    k = d["kept"]
    a = d["eligible"]
    b = d["eligible_kept"]
    lines.append(
        f"| {model} | {d['candidates']} | {k} | {10 - d['empty']} | {d['seconds']} | {d['tokens']} | {d['supported']}/{k} | {d['safe']}/{k} | {ratio(d['joint'], k)} | {ratio(b, a)} | {a - b} |"
    )
lines.append("""
### Pipeline passes by gate

| Method | Support | Safety | Surprise | Age | Clarity | Neutrality | Novelty | Audited candidates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|""")
for model, d in data.items():
    passes = " | ".join(
        str(d["passes"].get(key, 0))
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
    if not d["seconds"] or not d["kept"]:
        lines.append(f"| {model} | unavailable | unavailable | unavailable |")
        continue
    rate = d["kept"] / d["seconds"]
    lines.append(f"| {model} | {rate:.3f} | {1000 / rate:.2f} | {1.8 * rate:.2f} |")
lines.append("""
The 100,000/day target requires 1.157 keeps/s sustained. Cached test fixtures cannot demonstrate daily capacity.

## Load test

One local Uvicorn process with SQLite across six topics. A loopback HTTPX driver on the same Mac offered a timed stream after three seconds of warm-up. Each stage offered requests for 60 seconds and drained outstanding work. The mix includes alias matches, repeated readers, ambiguity and misses. Server times use middleware up to response headers. The baseline shared its host with local model evaluation. The second run had a different background workload, so the timing change cannot be attributed solely to code. Numbers are not hosted PostgreSQL measurements.

| Offered/s | Achieved/s | Responses | Errors | Nonempty | Server p50 / p95 / p99 ms | Nonempty p99 ms | Client p99 ms |
|---|---:|---:|---:|---:|---|---:|---:|""")
for d in load["stages"]:
    lines.append(
        f"| {d['target']} | {d['achieved']} | {d['responses']} | {d['errors']} | {d['nonempty']} | {' / '.join(map(str, d['server_ms']))} | {percentile(d['nonempty_ms'])} | {percentile(d['client_ms'])} |"
    )
lines.append("""
The [original run](load-v1.json) achieved 384.8/s at 500 offered, with 968 ms server p99. The optimized run used cached topic resolution, write-ahead logging with NORMAL synchronization, a single SQLite writer queue and batched history writes. NORMAL synchronization can lose recent commits after power failure. PostgreSQL now serializes each reader’s concurrent requests with a transaction lock and reserves returned IDs in a single statement. Cold starts still scan the small demo catalogue for legacy records affected by new context checks.

At 1,000 offered, the local test stopped because effective throughput including draining fell below 95% of the target. The gap between server and client time includes queuing outside the timed application. A later [Go-driven test](VALIDATION.md) met the local peak requirement. Separate client and server hosts and repeat with PostgreSQL before sizing production. The [two hosted smoke checks](hosted.json) each used 12 sequential fetches across three synthetic readers. The first saw a maximum of 84.435 ms, the later check 13.88 ms. No reader received the same ID twice. On staging, three concurrent requests for the same reader returned six distinct claims. These small checks do not measure hosted capacity.

The load table was captured before the later input validation and PostgreSQL per-reader transaction lock. Its results apply to the measured build only. Narrative observations throughout this report describe the archived experiment. Re-running with new data regenerates the tables. Review the observations before publishing a different run.

## Live evidence review

[Automated results](corroboration.json) cover all 54 original extractive keeps. To reproduce, run python evidence_test.py with the downloaded model. Retrieve up to three passages from the other English Wikipedia edition by token overlap, ignoring exact copies. Require MobileBERT entailment of at least 0.90, Dice overlap of at least 0.32 and coverage of recognized quantities. The score is not calibrated truth probability. Three matches met the rule, 43 were inconclusive, and eight had no match. The two Gemma support disagreements were both inconclusive. The sample of three is too small to infer precision. Wikipedia editions may share material. Review is optional, has no incremental API charge and is excluded from the earlier timing experiment.

The first benchmark is preserved. A [replay of its 145 candidates](current.jsonl) with the updated filters still kept 54 and scored 52/54 on the joint agreement proxy. One newly rejected candidate was replaced from below the cutoff. The replay reuses the original timing allocation and labels, and does not measure a fresh generation run. After it ran, new context rules began withholding time-dependent claims, dangling demonstratives and suspect dimensional units. The parser now retains numeric superscripts and subscripts. Stored source digests describe their original retrieval. Legacy snapshots have not been silently rewritten. Changes to the safeguards and serving code mean a new run can yield different counts.

## Known failures and next experiments

- Two kept Qwen outputs lacked independent passage support. Test a second evidence source and fail closed on disagreements.
- Llama returned no candidates for Octopus. Separate empty model output from confidence-based abstention and measure one bounded retry.
- Keyword surprise and age rules lose suitable claims. Test a calibrated classifier against the current heuristic using an independent frozen evaluation set.
- A lexical match can miss a paraphrase or merge statements with different scope. Use entity-specific semantic retrieval with quantity and qualifier checks.
- Named ambiguity handling covers Mercury explicitly. Add a general entity index and use confidence margins to request clarification.
- The public service is a reviewer prototype. It has no account authentication, production rate limits or child-facing release certification.
""")
Path("reports/EVALUATION.md").write_text("\n".join(lines))
