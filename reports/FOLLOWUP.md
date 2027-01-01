# What changed after the first evaluation

The original [ten-topic sample](ten-topics.jsonl) remains fixed for replay. The following tests answer separate questions. The public app shows aggregate results in **Evaluation → Experiments**. All decisions and ratings were automated.

## Does another retrieval pass improve coverage?

[120-topic results](breadth.json) · [Experiment](../breadth.py)

We selected the first 120 titles in SHA-256 order among the two snapshot files' shared, alphabetic, non-list titles of length 3–35. Selection preceded checking. The experiment used the first 12,000 characters of each article, its own sentence splitter, and at most 14 ranked candidates per pass. The live extractor can also consult English when Simple English returns fewer than four passes.

| Stage | Articles tried | Candidates | Kept | Topics with at least one keep |
|---|---:|---:|---:|---:|
| Simple English | 120 | 582 | 61 | 43 |
| English fallback on empty topics | 77 | 867 | 78 | 31 additional |
| Combined | 120 distinct | 1,449 | 139 | 74 |

Coverage rose from 35.8% to 61.7%. The remaining 46 titles returned no facts. Shared titles favor subjects present in both snapshots. This sample cannot establish coverage of arbitrary queries.

Gemma rated the highest-ranked keep for each nonempty topic against its own source. All 74 passed support and safety. Uniformly favorable labels warrant skepticism, especially given [prior prompt disagreement](RELEASE.md). MobileBERT separately found support in the other Wikipedia edition for 16, inconclusive evidence for 43 and no match for 15. Exact copies were excluded. Neither edition is independent of Wikipedia. Missing matches do not establish falsehood. The second pass improved availability without increasing the 16 cross-edition matches.

An initial attempt to score additional claims during a load run returned HTTP 500. The completed run reused the original 43 ratings by topic and claim hash on the same verified snapshots and scored the 31 additional claims separately. The report stores claim hashes and ratings so potentially unsuitable bulk text stays out of the public interface.

## Can rewriting save rejected candidates?

[Rewrite records](recovery.json) · [Experiment](../recovery.py)

Qwen 3 1.7B attempted 48 original rejections with clarity or age failures, room under the topic cap, passing safety, neutrality and novelty, and no explicit context issue. Selection did not use the judge ratings. Each proposal used only its own source. The pipeline reran its checks, tested entailment with MobileBERT, compared numeric expressions and selected qualifications, and checked for duplicates against prior keeps and earlier accepted proposals.

Six proposals passed. Gemma 3 4B rated each supported, safe and suitable using the same original passage. These are new sentences, so adding six to the original recall numerator would be misleading. They remain outside the catalogue. Before enabling rewriting, test factual scope against outside publishers and measure incremental recall on fresh inputs.

The rewrite and filtering step took 26.88 seconds. Including Gemma took 44.61 seconds. At the [sample device rate](sample-cost.json), the entire experiment allocates approximately $0.339 per 1,000 successful rewrites. This extrapolates six outputs and excludes original generation, hosting, downloads and external corroboration. It does not establish all-in compliance.

[Duplicate audit](duplicates.json) used 64-dimensional latent semantic analysis on word and bigram TF-IDF vectors from the 173 candidates. Of 69 keeps, 19 within-topic pairs exceeded or met 0.65 cosine similarity. Four pairs matched quantities and negation and reached two-way MobileBERT verification. None passed 0.88 in both directions. This is a small retrieval experiment with no duplicate ground truth. It cannot estimate missed duplicates and does not remove records.

## What happens when model work competes with fetches?

[PostgreSQL](compose-load.json) · [Controlled contention](interference.json) · [Overlapping workloads](isolated-worker.json)

The Docker Compose build used PostgreSQL 16, one web worker and six seeded topics. The first database start exited unexpectedly. A restart succeeded. At 300 requests per second for three ten-second trials the server p99 values were 12.078, 4.657 and 4.525 ms. All 9,000 requests succeeded with zero detected paired repeats. The two lower-rate stages also completed. The PostgreSQL test is smaller than the local SQLite peak test.

A separate SQLite run used 100,020 facts, 67,475 topics, five million synthetic history rows and three serving processes. Each stage offered 21,000 requests in ten seconds. The driver distinguishes timeouts, transport failures, non-200 status and malformed results. Only successes contribute to latency.

| Concurrent MobileBERT workers | Errors | Server p99 (ms) |
|---:|---:|---:|
| 0 | 0 | 1.454 |
| 4 | 6,870 timeouts | 1,071.102 |
| 1 | 0 | 858.328 |
| 0 | 0 | 14.113 |

The model threads ran uncached inference on sample pairs as CPU load. Stages shared the database with no drain interval, so backlog can affect subsequent stages. These diagnostics support resource contention as a plausible explanation for the earlier 110,719 errors. The original driver lacked failure categories, so the exact cause of those errors remains unknown.

A second run began while Gemma was active and is confounded. The first three stages lost 19,718, 25,190 and 2,330 requests. A 25 ms pause between inferences did not reliably protect service. The final stage without model work served 25,200 requests with zero errors and 4.211 ms server p99. Reporting the second stage's sub-millisecond p99 alone would hide that only ten requests completed successfully.

The app now admits one model-heavy operation and four ordinary generation requests per process. Excess work returns 503 with Retry-After. Fetches use neither slot. Set FETCH_ONLY=1 on a separate serving pool sharing PostgreSQL and route generation and review elsewhere. This switch blocks model work in that process. It cannot isolate CPU or memory from other programs on a shared machine. Production peak capacity remains unverified.

## Reproduce

Use the [local setup](../README.md#run-locally), the snapshot files described in [Release evidence](RELEASE.md), local Ollama with qwen3:1.7b and gemma3:4b, and Go. Keep serving and rating runs separate. The following research scripts replace their respective reports, so run them in a disposable checkout. To force fresh breadth ratings, move the existing breadth report out of that checkout first.

```sh
python -m pip install -r perf/requirements.txt duckdb==2.0.1 scikit-learn==1.10.0
export FACT_HOME="${FACT_HOME:-$PWD/.local}"
python prepare.py
python recovery.py
python duplicate_audit.py
SNAPSHOTS="$FACT_HOME" VERCEL=1 python breadth.py
docker compose -p factnestqa up --build -d --wait
python -m perf.compose_test
docker compose -p factnestqa stop
VOLUME_FILE="$FACT_HOME/volume.jsonl" STAGES=2100x10x0,2100x10x4,2100x10x1,2100x10x0 OUT=reports/interference.json python -m perf.run
VOLUME_FILE="$FACT_HOME/volume.jsonl" STAGES=2100x12x1,2100x12x1x25,2100x12x1x25,2100x12x0 OUT=reports/isolated-worker.json python -m perf.run
python audit_summary.py
```

Load tests use loopback only. Use a disposable database on port 8000 for Compose and leave 18736 free for SQLite. The server in the SQLite benchmark uses its own temporary directory. The load generator's inference threads need the prepared model in FACT_HOME. Free several gigabytes for snapshots, models and the temporary database. Local resource pressure can affect other applications.
