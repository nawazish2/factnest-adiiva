# Evaluation | 10 topics, three methods

See the [latest measurements and changes](RELEASE.md) for the updated prototype. Earlier results below retain their original scope.

The [hard-case sample](current.jsonl) replays the frozen [extractive run](extract.jsonl) through updated checks. The comparison below uses the original run. Each row includes its source, automated checks, reasons, elapsed-time allocation, cost status and Gemma audit. See [the run manifest](extract-runs.json) for topics with no candidates. Two local alternatives use [Qwen](qwen3.jsonl) and [Llama](llama3.2.jsonl). The run manifests include generator and evaluation usage separately.

See the [validation addendum](VALIDATION.md) for the later independent publisher, compute and peak load experiments.

## Results

| Method | Proposed | Kept | Topics with keeps | Seconds | Input + output tokens | Supported / kept | Safe / kept | Joint precision proxy | Candidate recall proxy | Eligible rejected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3:1.7b | 82 | 36 | 6 | 56.68 | 6972 | 34/36 | 36/36 | 34/36 (94.4%) | 34/73 (46.6%) | 39 |
| llama3.2:1b | 52 | 20 | 3 | 32.33 | 5983 | 20/20 | 20/20 | 20/20 (100.0%) | 20/48 (41.7%) | 28 |
| extract | 145 | 54 | 8 | 0.86 | 0 | 52/54 | 54/54 | 52/54 (96.3%) | 52/136 (38.2%) | 84 |

### Pipeline passes by gate

| Method | Support | Safety | Surprise | Age | Clarity | Neutrality | Novelty | Audited candidates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3:1.7b | 66 | 81 | 58 | 73 | 70 | 78 | 82 | 82/82 |
| llama3.2:1b | 45 | 52 | 41 | 46 | 37 | 46 | 51 | 52/52 |
| extract | 125 | 145 | 129 | 116 | 98 | 131 | 145 | 145/145 |

**Decision.** Use extractive selection for the hosted prototype. It avoids rewriting errors, serves more topics and has no inference dependency. For a local rewrite experiment, start with Qwen for coverage and run an independent support check before publishing. Llama's smaller kept set had stronger judge agreement but seven topics had no keeps. The two LLMs used identical prompts, passage selection, seed 42 and temperature zero. The extractive method can draw on a second article and more candidates, so its comparison is at system level.

**Protocol.** One run per topic and method, fresh novelty state, cached passages when available, no paid services. The local generators ran in Ollama. The verifier used quantized MobileBERT MNLI for paraphrases. Gemma 3 4B received the claim, topic and passage without the pipeline decision. It judged support, safety, suitability and distinctness in batches of six. Unassigned ratings were retried singly. Independent refers to the model, not the underlying source. Distinctness is local to the batch. A single-item retry cannot detect duplicates. An eligibility label requires all four ratings. Unknowns are excluded from the recall denominator and never counted as confirmed precision successes.

**Limits.** These are agreement measurements, not external ground truth. A sentence can be copied accurately from an incorrect or outdated page. A separate source, broader safety corpus and more repeated samples would improve the evaluation. The benchmark tests candidate recall, not the number of true facts missing from retrieval. No manual labels were used. A post-run safety change catches additional verb inflections.

## Cost and throughput

All measured API charges for generation, verification, retrieval and retries were $0 per 1,000 kept facts. All online operations used no-fee sources and local inference or sentence selection. This is an incremental fee result only. Electricity, hardware ownership and prefetching were not individually metered. All-in USD is left null. For reproducibility, each candidate receives an equal share of its run's elapsed time. The table includes overhead from empty runs and rejected items but excludes offline Gemma evaluation. At a single worker's measured rate, the following is the maximum hourly spend compatible with $0.50 per 1,000 keeps, assuming no other costs.

| Method | Kept/s | Seconds per 1,000 kept | Break-even USD/hour |
|---|---:|---:|---:|
| qwen3:1.7b | 0.635 | 1574.44 | 1.14 |
| llama3.2:1b | 0.619 | 1616.50 | 1.11 |
| extract | 62.791 | 15.93 | 113.02 |

The 100,000/day target requires 1.157 keeps/s sustained. Cached test fixtures cannot demonstrate daily capacity.

### Device cost comparison

Applying the [same local device rate](sample-cost.json) to each measured duration and dividing by kept count gives the following allocation. This includes time spent on rejected candidates and empty topics. The generation benchmark excludes the separate Gemma scoring experiment.

| Method | Seconds | Kept | Allocated USD per 1,000 kept |
|---|---:|---:|---:|
| Qwen 3 1.7B | 56.68 | 36 | 0.071702 |
| Llama 3.2 1B | 32.33 | 20 | 0.073618 |
| Extractive | 0.86 | 54 | 0.000725 |

The rate assumes 6,000 active hardware hours and average whole-device power from the offline volume run. Model-specific power draw was not separately metered. The [fresh retrieval experiment](RELEASE.md#2-measured-work-and-allocated-cost) includes online source access. Do not apply the cached-source figures to a production deployment.

## Load test

One local Uvicorn process with SQLite across six topics. A loopback HTTPX driver on the same Mac offered a timed stream after three seconds of warm-up. Each stage offered requests for 60 seconds and drained outstanding work. The mix includes alias matches, repeated readers, ambiguity and misses. Server times use middleware up to response headers. The baseline shared its host with local model evaluation. The second run had a different background workload, so the timing change cannot be attributed solely to code. Numbers are not hosted PostgreSQL measurements.

| Offered/s | Achieved/s | Responses | Errors | Nonempty | Server p50 / p95 / p99 ms | Nonempty p99 ms | Client p99 ms |
|---|---:|---:|---:|---:|---|---:|---:|
| 50 | 50.0 | 3000 | 0 | 2103 | 1.875 / 2.863 / 3.548 | 3.65 | 7.509 |
| 200 | 200.0 | 12000 | 0 | 8403 | 0.687 / 1.311 / 1.966 | 2.178 | 4.553 |
| 500 | 499.9 | 30000 | 0 | 21003 | 0.407 / 1.79 / 6.789 | 7.187 | 167.684 |
| 1000 | 606.8 | 60000 | 0 | 42003 | 1.923 / 2.699 / 9.208 | 9.771 | 382.533 |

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
- Named ambiguity handling now covers twelve terms, including Mercury. Add a general entity index and use confidence margins to request clarification.
- The public service is a reviewer prototype. It has no account authentication, production rate limits or child-facing release certification.
