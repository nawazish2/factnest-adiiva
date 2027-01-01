# FactNest requirements and evidence

The runnable prototype covers generation, catalogue retrieval and model comparison. The strongest evidence is the replayable sample. The largest uncertainties are child safety, independent truth checks and operating cost at full scale.

## Eight hand-in items

| Item | What to inspect | Verification and limits |
|---|---|---|
| 1. Runnable repository | [Setup and commands](../README.md#run-locally) | Python 3.12 installation and SQLite tests verified in a fresh environment. Docker Compose and PostgreSQL were exercised locally. See [follow-up measurements](FOLLOWUP.md). |
| 2. Deployed URL | [Explore](https://factnest-adiiva.vercel.app/) and [Catalogue](https://factnest-adiiva.vercel.app/#catalogue) | Generate Saturn, choose Fetch as reader, then Fetch next. The public service uses PostgreSQL. Continued availability depends on hosting and database limits. |
| 3. Demo video | [Captioned app walkthrough](../FactNest-demo.mp4) and [transcript](DEMO.md) | 2 minutes 33 seconds. Saturn generation, evidence, rejections, two catalogue fetches, reader history, ambiguity and evaluation. |
| 4. Design note | [Four pages](../FactNest-design.pdf) | Generation and fetch diagrams on pages 1 and 2. Capacity and first-month serving estimate of $864 on page 3. Trade-offs on page 4. Generation is a separate budget. |
| 5. Sample JSON Lines | [Candidate records](ten-topics.jsonl) and [cost allocation](sample-cost.json) | Ten nonempty groups, 173 decisions, 69 kept and 104 rejected. Each row includes the passage, source, checks, score, decision and cost share. Failed candidates include reasons. |
| 6. Measured evaluation | [Interactive results](https://factnest-adiiva.vercel.app/#evaluation), [measurements](RELEASE.md) and [ratings](sample-review.json) | Automated precision and recall proxies, local cost allocations and measured load. Scope below. |
| 7. Model comparison | [Benchmark](EVALUATION.md) and [summary](summary.json) | Qwen 3 1.7B, Llama 3.2 1B and extractive selection. The hosted path uses extraction for coverage and speed. Qwen retained the highest fraction of eligible candidates. |
| 8. Failure cases | [Failure analysis](EVALUATION.md#known-failures-and-next-experiments) and [later tests](RELEASE.md) | Examples include context loss, evidence gaps, prompt disagreement and contention. Each has a proposed next test or design change. |

## What the tests exercise

- **Generation** — [replay](../tests/test_brief.py) compares each decision, reason, score, check and source with the sample. It checks the top-ten cap, order and rerun stability. [Additional cases](../tests/test_system.py) exercise short outputs, dangerous suggestions, context and ambiguity. Mercury and the empty topic are in the [original benchmark](extract-runs.json).
- **Catalogue** — [system tests](../tests/test_system.py), [regressions](../tests/test_regressions.py) and [scale tests](../tests/test_scale.py) cover aliases, plurals, misspellings, disambiguation, age, safety, unknown topics, duplicate suppression, reader reservations, withdrawal and audit history. Lexical matching misses some paraphrases. A reader must reuse their identifier.
- **Evidence** — [traceability tests](../tests/test_handoff.py) reconcile the source, digest, cost shares and ratings. [Benchmark tests](../tests/test_release.py) reconstruct per-check totals. Run python audit_summary.py after regenerating the frozen reports to refresh the public aggregates. No facts were manually scored.

## Interpreting the numbers

| Question | Observed evidence | Boundary |
|---|---|---|
| How many keeps were supported and safe? | Gemma 3 4B rated 67 of 69 positively (97.1%). | The model saw the same passage as the pipeline. Real-world correctness and suitability for children remain uncertain. |
| How many eligible candidates were lost? | 96 of 163 eligible candidates were rejected. Candidate recall was 67/163 (41.1%). | Eligibility uses four automated judgments. This excludes facts the generator never proposed. |
| Was the $0.50 ceiling met? | [Fresh standard run](recheck-cost.json) recorded 54 keeps in 4.428 seconds and 0.03319 Wh. [Allocation](accounting.json) was $0.00375 per 1,000 under a 6,000-hour device life. | Includes rejected work and checks, with zero application retries. Hardware allocation is assumed. No measured all-in hosted bill. |
| Can it keep 100,000 facts daily? | [Offline batch](volume.json) kept 100,000 in 64.37 seconds from local snapshots. | This excludes fresh retrieval, independent review and live publication. The fresh independent path kept only 3 in 6.82 seconds, below the required sustained rate. |
| How fast was the catalogue? | [Isolated test](peak-volume.json) served 126,000 requests over 60 seconds at 2,100/s. Server p99 was 2.957 ms with zero errors. | Three local workers, 100,020 facts, 67,475 topics and five million synthetic history entries. [Competing model work](peak-volume-contention.json) caused 110,719 errors. No claim of full-scale or hosted peak performance. |

The ten-topic sample differs from the original model benchmark. Saturn and Penguin replace Mercury and Zorvathia to provide ten nonempty groups. The original extractive comparison has 145 candidates and 54 keeps. The [outside-source review](review-summary.json) uses that earlier group. Its 15 Gemma matches measure a different procedure from the live MobileBERT gate.

## Implementation and assistance

Python 3.12, FastAPI, Uvicorn, SQLAlchemy, SQLite, PostgreSQL with psycopg, HTTPX, Beautiful Soup, HTML, CSS, JavaScript and SVG. Vercel hosts the application and Neon hosts PostgreSQL. Local experiments use Ollama, Qwen, Llama and Gemma. MobileBERT MNLI uses ONNX Runtime and Hugging Face tokenizers. DuckDB reads Wikimedia snapshots. The HTTP load driver uses Go. See the [dependencies](../requirements.txt), [local environment](../requirements-local.txt), [source attribution and AI disclosure](../README.md#attribution-and-disclosure).
