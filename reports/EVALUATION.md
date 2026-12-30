# Evaluation | 10 topics, three methods

The primary sample is [extract.jsonl](extract.jsonl), the method served by the public API. Each row includes its source, automated checks, reasons, elapsed-time allocation, cost status and Gemma audit. See [the run manifest](extract-runs.json) for topics with no candidates. Two local alternatives use [Qwen](qwen3.jsonl) and [Llama](llama3.2.jsonl). The run manifests include generator and evaluation usage separately.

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

## Load test

One local Uvicorn process, SQLite, 50 active facts across six topics. A loopback HTTPX driver on the same Mac offered a timed stream after three seconds of warm-up. Each stage offered requests for 60 seconds and drained outstanding work. The mix includes alias matches, repeated readers, ambiguity and misses. Server times use middleware up to response headers. Local model evaluation ran on the same machine. Numbers are not hosted PostgreSQL measurements.

| Offered/s | Achieved/s | Responses | Errors | Nonempty | Server p50 / p95 / p99 ms | Nonempty p99 ms | Client p99 ms |
|---|---:|---:|---:|---:|---|---:|---:|
| 50 | 50.0 | 3000 | 0 | 2103 | 2.243 / 4.944 / 8.761 | 9.436 | 16.291 |
| 200 | 200.0 | 12000 | 0 | 8403 | 1.319 / 1.946 / 3.236 | 3.822 | 6.133 |
| 500 | 384.8 | 30000 | 0 | 21003 | 156.167 / 426.064 / 968.022 | 947.938 | 1050.362 |

The test stopped at 500 offered requests/s after saturation. SQLite serializes write reservations. The shared client host can also be a bottleneck. Move history to partitioned PostgreSQL, batch reservations, isolate the load generator and measure again before claiming the 2,000/s target.

## Known failures and next experiments

- Two kept Qwen outputs lacked independent passage support. Test a second evidence source and fail closed on disagreements.
- Llama returned no candidates for Octopus. Separate empty model output from confidence-based abstention and measure one bounded retry.
- Keyword surprise and age rules lose suitable claims. Test a calibrated classifier against the current heuristic using an independent frozen evaluation set.
- A lexical match can miss a paraphrase or merge statements with different scope. Use entity-specific semantic retrieval with quantity and qualifier checks.
- Named ambiguity handling covers Mercury explicitly. Add a general entity index and use confidence margins to request clarification.
- The public service is a reviewer prototype. It has no account authentication, production rate limits or child-facing release certification.
