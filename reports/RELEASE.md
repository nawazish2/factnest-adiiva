# Release evidence · 31 December 2026

The [original model benchmark](EVALUATION.md) and [earlier prototype measurements](VALIDATION.md) remain available. This page records follow-up tests on the updated pipeline. Results apply to different workloads and should be compared only within each experiment.

## Evaluation of the delivered ten-topic file

The [sample](ten-topics.jsonl) includes 173 candidates from ten nonempty topics. The pipeline retained 69 and rejected 104. [Automated ratings](sample-review.json) cover every row. Gemma 3 4B received each claim, topic and source passage without the decision. For 145 entries the topic, claim, passage and source hash exactly matched the frozen audit, so their ratings were reused. The same procedure scored all 28 new Saturn and Penguin entries. No manual labels were added.

| Question | Observed result | Meaning |
|---|---:|---|
| Did the judge find the retained statement supported and safe? | 67/69 (97.1%) | Passage-based precision proxy |
| How many eligible candidates did the system retain? | 67/163 (41.1%) | Candidate recall proxy |
| How many eligible candidates did the system reject? | 96/163 (58.9%) | Includes filtering and the ten-result limit |

Among the 96 rejected candidates that the judge marked eligible, 53 failed standalone clarity, 32 age fit, 19 surprise, 18 source or context checks and 14 neutrality. Two failed only the ranking cap. Gate counts overlap. The largest opportunity is to generate clearer standalone sentences while preserving source qualifiers.

Eligibility requires support, safety, suitability and distinctness in the automated review. This measures agreement with a model that sees the same passage. It cannot establish truth in the world. The independent publisher analysis below uses the original 54 keeps and a different question. The smaller comparison set deliberately includes ambiguity and abstention.

The [sample ledger](sample-cost.json) times the entire local batch from SQLite setup through publication using bundled sources. It values measured wall time at the device rate explained in section 2. Each JSONL row has a candidate cost share. Each kept row also shows the cost per keep including rejected work. These are two allocations of the same total, so never add them together. The provider fee is zero. The actual all-in invoice remains unknown. Fresh-source tests are a better basis for operational planning.

## 1. Evidence quality and failure handling

Standard generation checks whether the proposed text appears in a source. That test alone cannot detect an error in the source. The original Gemma comparison found support and safety for 52 of 54 keeps when given the source evidence. Treat this as agreement with the passage.

The [expanded review](expanded.json) adds 12 publisher pages and preserves the MobileBERT cutoff of 0.90, token overlap floor of 0.32, numeric checks and polarity check. Pages are fetched concurrently, then ordered deterministically. In the original pool of 54 keeps, outside support rose from 1 to 2. Ten were inconclusive and 42 lacked a qualifying passage. The original run scored weak overlaps as inconclusive. The new prefilter skips those before inference, so only the positive counts are directly comparable. Expanding the strict search to 28 candidates per edition returned three supported statements across Moon and Volcano. Uncertainty still dominates. A fresh independent run now replaces stale approvals transactionally and preserves the prior run record.

### Can another model confirm the result?

[Gemma 3 4B](blind-review.json) received up to four passages from other publishers, with the original decision hidden. Each passage needed two shared content terms and coverage of recognized quantities. The judge had to identify the passage supporting the entire claim. Invalid rows were retried individually with constrained output. All 145 original candidates plus one additional strict result have records. No reviewer assigned fact labels by hand.

| Original decision | Outside match | Unresolved | No matching passage |
|---|---:|---:|---:|
| Kept | 15 | 15 | 24 |
| Rejected | 17 | 32 | 42 |

All three independent-mode keeps also received a Gemma support match. This tiny, selected group shares the retrieval corpus with MobileBERT. The judges use different thresholds and evidence selection. Do not combine their positive counts. Seventeen rejected statements received support, but might still fail age, format, safety or novelty checks. The result does not establish that all seventeen should be published.

**Safety disagreement.** The [combined judge](blind-review.json) gave a positive safety rating to 5 of the 30 original keeps with retrieved passages. It withheld a positive safety rating from 25. No rating was available for the other 24. Combining that safety rating with outside support leaves 2 matches. The prompt combined evidence selection, suitability and safety in one response.

A [separate safety-only pass](safety-only.json) used the same model and omitted evidence, interest and accuracy questions. It returned code 0 (no unsafe category identified) for 54 of 54 original keeps. The two prompts disagreed on 25 of the 30 comparable safety decisions. Outside support plus a code 0 in the separate pass covers 15/54 original keeps and 3/3 strict keeps. See the [joined results](review-summary.json). Neither prompt has a calibrated error rate. Do not treat an automated negative as proof that content is dangerous, or a positive as permission to publish directly to children. Safety-sensitive release decisions require a separately validated classifier and a disagreement queue.

In the original passage-based review, 52 of 136 candidates meeting the automated eligibility rubric were kept (38.2% candidate recall). Eighty-four eligible candidates were lost by that proxy. These are conditional metrics. The outside review leaves many candidates unresolved. The evidence cannot identify the actual fraction of all claims that are true and safe.

The [ten-topic sample](ten-topics.jsonl) contains 173 candidate records including 69 keeps. It substitutes Saturn and Penguin for two zero-candidate inputs so reviewers can inspect ten nonempty groups. The original [hard-case manifest](extract-runs.json) retains both Mercury and Zorvathia. [Original candidate decisions](current.jsonl) remain the denominator for the model comparison.

The [public smoke test](hosted-release.json) checked ambiguity during generation and reader fetches. The public runtime kept three Moon statements with NASA matches and one Volcano statement with British Geological Survey support. A second request from each reader returned nothing. The local run kept two Moon statements. Platform-dependent scores and changing source availability can change the strict output.

The API prompts for 12 ambiguous names with explicit choices. Test Python, Apple, Jaguar or Mercury. Known aliases take priority. Larger catalogues index first and last trigrams to narrow approximate spelling matches. Unlisted ambiguities and misspellings affecting both ends remain difficult. Real source pages can move or return no usable text.

## 2. Measured work and allocated cost

| Local workload | Candidate decisions | Kept | Elapsed | USD per 1,000 at 6,000 hours | At 2,000 hours |
|---|---:|---:|---:|---:|---:|
| Standard, fresh web sources | 145 | 54 | 4.428 s | 0.00375 | 0.01119 |
| Independent, fresh web sources | 383 | 3 | 6.816 s | 0.10347 | 0.30968 |
| Offline snapshots, standard | 471,495 | 100,000 | 64.369 s | 0.0000293 | 0.0000877 |

[Meter readings and per-topic counts](recheck-cost.json) · [Resource allocation](accounting.json) · [Bulk run and input hashes](volume.json)

The fresh runs use four workers and empty SQLite catalogues, with model weights already on disk. Timed work includes source retrieval, generation, rejected candidates, automated checks and database writes. Each batch recorded zero application retries and zero source or inference API fees. Standard yielded 12.20 keeps/s. Independent yielded 0.44/s, below the 1.16/s daily target. Both are small samples. The independent mode is optional and should continue to abstain on missing evidence.

A [separate staging experiment](stages.json) loaded fresh publisher pages and initialized the model in 5.415 s. Processing with those inputs took 0.288 s for three keeps (10.41/s). A timeout and three HTTP failures are included in the setup time. The combined 5.703 s is still below target in throughput. Prestage snapshots and overlap retrieval with verification in a future sustained test. Do not extrapolate the cached portion alone to a daily production rate.

Charge the full device purchase price over 6,000 active hours (three years at 2,000 hours per year, no residual value). The second scenario charges the same device over just 2,000 hours. Multiply elapsed seconds by the hourly rate divided by 3,600. Add the operator's electricity tariff times watt-hours divided by 1,000. Multiply rupees by 1,000 and divide by keeps and 92.84 INR/USD, the [Federal Reserve reference for December 24](https://fred.stlouisfed.org/series/DEXINUS). The calculation uses local input prices. Reproduction accepts DEVICE_INR and KWH_INR as environment variables.

Battery current and voltage yielded 0.21591 Wh for the bulk run and 0.03319 Wh for fresh standard. The strict sample did not change, so the calculation uses the bulk average of 12.08 W for that row only. Battery measurements include background activity, are coarsely sampled and omit charger losses. Hardware life is assumed. These are allocated local costs, with no extra data plan charge, excluding deployment, research experiments and one-time model or dataset downloads. A production invoice and compliance with an all-inclusive hosted ceiling remain unverified.

## 3. Daily volume

The bulk path read 254,229 articles from the [Wikimedia 20231101 snapshots](https://huggingface.co/datasets/wikimedia/wikipedia), ran the standard checks and wrote 100,000 distinct outputs to local disk. It rejected 371,495 candidates. The input was already local. No visitor traffic, external publisher calls, live catalogue publication or language model generation ran inside that timed path.

Bulk selection scans the first 12,000 characters per article and requires the first title word in the sentence. It considers up to 14 sentences per article. It uses the same checks and ranking as the default API, plus an indexed version of lexical deduplication. For Jaccard similarity of at least 0.66, at least 66% of the larger set must intersect. Indexing each ordered set through its first size minus ceiling of 66% of size plus one terms guarantees a common prefix token for qualifying nonempty pairs. Exact normalized strings are tracked separately. Regression tests compare the index with pairwise decisions. This will miss some paraphrases.

This establishes one day's target count for offline extraction. The 100,000 records are a capacity dataset and were kept outside the public catalogue. They have no independent quality certification. Dated articles, short title collisions and boilerplate can all slip through the automated checks.

## 4. Fetch under load

[Isolated run](peak-volume.json) · **2,100 requests/s, 2.957 ms server p99, 3.075 ms client p99**, zero errors or repeated IDs in 126,000 requests over 60 seconds. SQLite held 100,020 facts across 67,475 topics and five million synthetic histories before warm-up. The larger run now checks a vocabulary revision before rebuilding the topic list. A trigger advances that revision when facts are inserted, withdrawn, renamed or deleted.

**Resource isolation matters.** During concurrent local model work the [initial test](peak-volume-before.json) reached 2,077/s but 732 ms server p99. An [experimental SQLite configuration](peak-volume-trial.json) had 66,915 failed requests and was reverted. The [updated index under contention](peak-volume-contention.json) still had 110,719 failed requests. The passing run used the same revision logic with no competing model job. These uncontrolled background loads prevent attributing the improvement to an index alone. Run generation and serving on separate capacity. A long-lived shared laptop process is a poor deployment choice.

The Go driver sends a fixed 20-request mix to three local Uvicorn workers over loopback after warm-up, using six popular topics, one ambiguous query and a miss. Each pair of Cattle and cow reads shares a reader and checks for repeated IDs. Requests use new readers against a five-million-row background history, with one common prior fact per synthetic reader and sequential fixed-width keys. This tests index size and reservation contention. It does not simulate an even distribution of cold topic lookups, long histories or the full 50-million-fact service. Server timing stops at response headers. See client timings for transfer and queuing.

## Reproduce

Use the local requirements, performance dependencies and Go described in [Validation](VALIDATION.md). Keep the large files outside the repository. Match SHA-256 digests to volume.json. Store 20231101.simple/train-00000-of-00001.parquet as simple.parquet and 20231101.en/train-00000-of-00041.parquet as en.parquet. Provide an absolute FACT_HOME directory. Use a disposable checkout because these commands replace reports.

```sh
python -m pytest -q
python ten_topics.py
# Requires Gemma 3 4B in local Ollama for new candidate ratings
python sample_review.py
python prepare.py
python expanded_eval.py
python cached_batch.py
# With gemma3:4b available via local Ollama
python blind_review.py
# Retry incomplete rows only if the review reports judge errors
RESUME_REVIEW=1 python blind_review.py
python safety_review.py
python review_summary.py
python -m pip install duckdb==2.0.1
python volume.py "$FACT_HOME/simple.parquet" "$FACT_HOME/en.parquet"
# Unplugged Mac with battery telemetry
COST_REPORT=reports/recheck-cost.json python measure_cost.py
# Supply local DEVICE_INR and KWH_INR before allocation
python accounting.py
VOLUME_FILE="$FACT_HOME/volume.jsonl" OUT=reports/peak-volume.json python -m perf.run
```
