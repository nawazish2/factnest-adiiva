# Validation addendum • 31 December 2026

See the [latest measurements and changes](RELEASE.md) for the updated prototype. Earlier results below retain their original scope.

This addendum supersedes the earlier capacity and evidence limitations where the new tests provide additional measurements. No reviewer email was sent.

## 1. Independent evidence

Select **Require independent publisher support**, enter **Moon** and generate. Keep the checkbox enabled and fetch as a reader. The same option is available as `"independent": true` on POST /runs and POST /fetch. The default mode is unchanged. Catalogue reads only return records with a saved positive publisher check in independent mode.

The primary extractive source is Wikipedia. The separate [publisher list](../publishers.py) covers selected topics with sources such as [NASA](https://science.nasa.gov/moon/facts/), [USGS](https://pubs.usgs.gov/gip/volc/types.html), [Smithsonian National Zoo](https://nationalzoo.si.edu/animals/cow) and [Oceana](https://usa.oceana.org/blog/creature-feature-most-uncommon-common-octopus/). A different publisher may still share underlying references.

The checker scores up to five related passages. It requires a MobileBERT entailment score of at least 0.90, token Dice overlap of at least 0.32, coverage of recognized quantities and agreement on simple negation. Evidence records include the page URL, timestamp, page hash, sentence index and passage hash. A missing or unreadable publisher page cannot supply a positive check. The second Wikipedia edition appears separately in the review tool and never qualifies as an outside publisher.

| Frozen method | Original keeps | Outside matches | Inconclusive | No related passage |
|---|---:|---:|---:|---:|
| Extractive replay | 54 | 1 | 35 | 18 |
| Qwen | 36 | 2 | 27 | 7 |
| Llama | 20 | 1 | 17 | 2 |

These are [evidence coverage counts](external.json), not precision. A separate [Gemma check](independent-judge.json) used up to eight outside passages per claim and no pipeline verdicts. It found four potential matches among the 54 extractive claims, with 36 unresolved, 11 without a match and three quantity mismatches. Its matches did not overlap the MobileBERT match. Do not combine the two counts or infer that the other claims are false. The strict mode favors abstention. More independent sources, calibration and repeated tests are needed before a child-facing release.

The [hosted check](hosted-independent.json) returned two Moon claims linked to NASA. The same reader received no repeats and a topic without a configured publisher returned zero claims. For one identical claim and passage, the local score was 0.8569 and the hosted score 0.9104. The passage hashes match. The difference crosses the cutoff. The cause has not been isolated. Runtime and numerical variation are possible explanations. Scores are not truth probabilities.

## 2. Peak HTTP test

| Run | Requests | Achieved/s | Server p50 / p95 / p99 ms | Client p99 ms | Nonempty p99 ms | Errors / repeated IDs |
|---|---:|---:|---|---:|---:|---:|
| [First](peak.json) | 126,000 | 2,100 | 0.225 / 0.535 / 25.000 | 26.387 | 26.411 | 0 / 0 |
| [Final](peak-final.json) | 126,000 | 2,100 | 0.229 / 0.821 / 19.296 | 20.225 | 20.242 | 0 / 0 |

Both runs met the 2,000/s and under-50-ms server p99 targets on the small prototype. The initial Python driver experiment remains in [EVALUATION.md](EVALUATION.md). The new setup changes the driver, HTTP implementation and worker count, so no single optimization explains the improvement.

A Go process scheduled loopback HTTP requests independently of responses for 60 seconds after three seconds of warm-up. Three Uvicorn workers used uvloop, httptools and one SQLite WAL database on an Apple M4. The database was initialized before worker startup. The six topics contained 50 facts. Each run returned 113,400 nonempty responses with two IDs each. The other 10% tested ambiguity and misses. Each group of 20 requests included two requests using the same reader with Cattle and cow. The driver verified the response header, count, HTTP status and duplicates within pages and across those paired reads. Server timing ends at response headers. Achieved throughput includes draining the final requests. This does not test 50 million records, five million existing reader histories or public Vercel and Neon capacity.

## 3. Compute and cost

Ten topics, fresh local source caches, separate empty databases, the same Apple M4 and no paid inference. The instrumented call includes retrieval, rejected candidates, checks, publication, database initialization and writes. The independent variant also loads the preinstalled ONNX model and scores outside passages. No retries occurred. Source retrieval time and rejected candidates are included in the numerator. The offline research evaluation, model installation, idle hosting and subsequently requested reviews are separate.

| Run | CPU s | Wall s | Candidates / kept | Process peak MiB | Scenario USD / 1,000 kept |
|---|---:|---:|---:|---:|---:|
| [Serial standard](cost.json) | 1.417 | 8.473 | 145 / 54 | unavailable | 0.00425 |
| Serial independent | 3.714 | 14.967 | 145 / 1 | unavailable | 0.40150 |
| [Four-worker standard](cost-batch.json) | 1.092 | 2.629 | 145 / 54 | 126.2 | 0.00140 |
| Four-worker independent | 3.147 | 5.280 | 145 / 1 | 240.8 | 0.14445 |

The four-worker run uses four concurrent topic tasks in one process. Peak memory is the process high-water mark. Standard mode produced about 20.54 keeps/s on this batch. Independent mode produced about 0.19/s, below the sustained 1.157/s required for 100,000 daily keeps. Neither is a day-long throughput measurement.

**Actual incremental model and source API charges were $0.** Total electricity and ownership costs remain unknown. The battery provided only one distinct voltage/current pair per test, so the energy field is null. The hosting usage query returned no attributable cost data. A zero invoice for all compute is not claimed.

**Price sensitivity.** To value measured resource time, the scenario uses [Cloud Run request-based list rates](https://cloud.google.com/run/pricing) of $0.000024 per active vCPU-second, $0.0000025 per GiB-second and $0.40 per million requests. Assume one active 1-vCPU, 1-GiB instance per batch, ten requests and no free allowance. Multiply wall time rounded up to a tenth of a second by the two compute rates, add request charges and multiply by 1,000 divided by keeps. This is a normalized price comparison, not a deployment invoice. A different machine, network, storage, cold starts and idle time can change the result. With only one strict keep the denominator is especially unstable. The $0.50 all-in target is not certified.

## Reproduce

Use Python 3.12 with requirements-local.txt and perf/requirements.txt. Run from the repository root. The load driver requires Go and the supplied benchmark uses macOS or Linux with uvloop. The cost meter uses macOS battery telemetry while unplugged. The Gemma experiment requires the model in Ollama. Research scripts replace their corresponding reports, so run in a separate copy to preserve the original measurements.

```sh
python prepare.py
python external_eval.py
python audit_external.py
python -m perf.run
COST_WORKERS=1 python measure_cost.py
COST_WORKERS=4 python measure_cost.py
```
