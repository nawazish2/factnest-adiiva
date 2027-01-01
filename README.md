# FactNest

FactNest selects up to ten short facts for readers aged 6–12, records evidence and rejection reasons, then serves unseen facts by reader. The default checks use source text. For a stricter demonstration, enable independent publisher support.

## Reviewer guide

[Requirements and evidence](reports/BRIEF.md) · [Interactive sample audit](https://factnest-adiiva.vercel.app/#evaluation)

Choose **Sample audit** to inspect a topic, **Models** for the original comparison or **Cost & load** to vary the device lifetime. Open **Experiments** for the [120-topic comparison, rewrite experiment and load failures](reports/FOLLOWUP.md). Each fact has **Checks → Trace this decision** and a cost breakdown.

| Requested item | Where to check it |
|---|---|
| 1. Runnable project | [Local setup](#run-locally) with Python 3.12 and SQLite. The ZIP contains the source and fixtures. |
| 2. Live demonstration | [Open FactNest](https://factnest-adiiva.vercel.app/) and try the steps below. No account needed. |
| 3. Video | [Watch the app walkthrough](FactNest-demo.mp4) · 2 minutes 33 seconds · [Transcript](reports/DEMO.md) |
| 4. Design and trade-offs | [Four-page design note](FactNest-design.pdf) · diagrams on pages 1–2, capacity on page 3 and Ballast and Drift on page 4 |
| 5. Ten-topic JSONL | [173 candidate records](reports/ten-topics.jsonl) · 69 kept, 104 rejected · [cost ledger](reports/sample-cost.json) |
| 6. Measurements | [Sample evaluation, time, cost and load](reports/RELEASE.md) · [individual automated ratings](reports/sample-review.json) |
| 7. Model benchmark | [Three methods compared](reports/EVALUATION.md) · [results by check](reports/summary.json) |
| 8. Failure cases | [Known failures and next experiments](reports/EVALUATION.md#known-failures-and-next-experiments) · [evidence disagreements and load failures](reports/RELEASE.md) |

## Try the demo

1. Choose **Saturn**. Open **Checks** beside a fact to inspect its evidence, then review **Rejected**. The **Duplicates** tab groups candidates rejected solely as repeats. Candidates with additional failed checks stay under **Rejected**. Repeating a run can add zero new facts while previously saved facts remain available.
2. Choose **Fetch as reader**. Fetch again with the same reader, then choose **New reader**. The same reader should receive different IDs until eligible facts run out. Use invented IDs.
3. Under **Test hard cases**, try **Mercury** for ambiguity, **Cow** for Cattle, **Godzilla** for fiction or **Ganesha** for belief attribution. **Zorvathia** opens an empty catalogue result.
4. Return to **Explore**. Enable **Require independent sources**, enter **Moon**, then fetch with that option enabled. Inspect the publisher link. Availability and model scores may vary. [Recorded public results](reports/hosted-release.json) show the tested behavior.
5. In **Evaluation**, filter **Sample audit** to Saturn, compare the separate benchmark under **Models**, then open **Cost & load**. Switch **Device life** to 2,000 hours to see how the local cost changes.

[API documentation](https://factnest-adiiva.vercel.app/docs) · [Hard-case candidate output](reports/current.jsonl) · [Hard-case manifest](reports/extract-runs.json) · [Large local load test](reports/peak-volume.json)

**Live AI review** — Generate Volcano and select **Cross-check with AI** under **Checks** for a kept fact. The server retrieves up to three related sentences in another Wikipedia edition, ignores exact copies and runs MobileBERT MNLI on demand. It displays the strongest passage, support score, quantity check and source link. An inconclusive result leaves the original catalogue decision unchanged. The two editions can share sources.

The [54-claim cross-check](reports/corroboration.json) found 3 supported matches, 43 inconclusive results and 8 without a related passage. All 3 matches also passed the separate Gemma support check. The other 51 cannot be treated as false claims. Review is deliberately optional and stays off the fetch path.

The public service selects exact source sentences with automated filters. It uses Vercel, FastAPI and Neon PostgreSQL. The local experiment also tests two Ollama generators with an ONNX verifier. The optional AI checker runs within the Vercel function. The demo does not call a developer laptop or a paid API. This is a research prototype for adult reviewers. Neither source matching nor an automated judge guarantees truth or child safety.

## Checks and limitations

Run the test suite from a fresh checkout. It uses disposable SQLite databases and saved fixtures. The [QA notes](reports/QA.md) describe the separate PostgreSQL and browser checks. Cloud hosting, Ollama model downloads and AI review require network access. The free deployment remains a reviewer prototype, with heuristic age, safety and interest checks. The original timing and label data are retained even when updated rules change the publication decision.

## Run locally

Use Python 3.12. SQLite is the default. For PostgreSQL set DATABASE_URL or run `docker compose up --build`. The [Docker Compose test](reports/FOLLOWUP.md) used a local PostgreSQL 16 database.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn main:app --port 8000
```

Open http://127.0.0.1:8000. On a fresh clone the included snapshots support offline examples. Other topics require outbound HTTPS to Wikipedia. The first AI review downloads pinned tokenizer and ONNX assets from Hugging Face into FACT_HOME/nli and verifies SHA-256 digests. Run python prepare.py to prefetch them. Requests for an unknown topic never trigger generation on the fetch path.

```sh
curl -X POST localhost:8000/runs -H 'Content-Type: application/json' -d '{"topic":"Cow"}'
curl -i -X POST localhost:8000/fetch -H 'Content-Type: application/json' -d '{"topic":"Cattle","reader":"A","limit":2,"age":9,"strict":true}'
```

For an authorized operator with database access, run `python catalogue.py FACT_ID "reason"` in the same environment. GET /facts/{id} retains the withdrawal record. No public delete or admin key is exposed. The prototype records a fact as seen at transaction commit, so failed network delivery can suppress an unseen item.

## Reproduce the experiment

Use a separate Python 3.12 environment with Ollama running. The measured local stack is recorded in requirements-local.txt. Set FACT_HOME to an empty disposable directory for a fresh run. The scripts reuse completed topic files by default. New reports replace files in reports/.

```sh
python -m pip install -r requirements-local.txt
ollama pull qwen3:1.7b
ollama pull llama3.2:1b
ollama pull gemma3:4b
python prepare.py
python bench.py
VERCEL=1 python baseline.py
python evaluate.py
python summarize.py
python replay.py
python evidence_test.py
python load_test.py
python report.py
```

Set GENERATOR=qwen3:1.7b or GENERATOR=llama3.2:1b before starting the local API to use the respective LLM. Leave it unset for the free extractive pipeline. Never expose an Ollama server to the internet. The optional live_smoke.py tests the hosted app using three pseudonymous readers and writes their history, so it is separate from the offline tests. The load script starts its own disposable local server on port 18736. It does not load test the public URL.

- **sources.py** normalizes aliases, fuzzy matches and returns choices for twelve ambiguous names. It stores retrieval timestamps, links and page digests. **extract.py** ranks source sentences for the public service.
- **generate.py** supplies numbered excerpts to a local model with structured output and fixed sampling settings. **verify.py** applies quantity and qualifier guards, MobileBERT entailment for rewrites, rule-based checks, ranking and duplicate detection.
- **catalogue.py** applies uniqueness and reader exclusions within transactions. **main.py** serves the API and static dashboard.
- **bench.py**, **baseline.py**, **evaluate.py** and **summarize.py** collect and score the experimental runs. A topic with no candidates appears only in its run manifest.
- **load_test.py** reports server and client p50, p95 and p99 in that order. Stop after errors, p99 above 50 ms or throughput below 95% of offered rate.

## Attribution and disclosure

Snapshots and saved excerpts contain adapted text by English and Simple English Wikipedia contributors. Each snapshot has the originating article URL, which links to the edit history. Citations, markup and some whitespace were removed. Article text and adaptations are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See [MobileBERT MNLI](https://huggingface.co/Xenova/mobilebert-uncased-mnli) for the verification model. Model weights are downloaded separately.

OpenAI Codex assisted with planning, architecture, code, tests, deployment, automated experiments, documentation and the captioned video, transcript, browser checks and follow-up experiments. Candidate decisions and evaluation labels are generated programmatically. No manual fact labels were supplied.

The interface uses AI-generated natural history illustrations for navigation. They are decorative and play no role in checking facts. Newsreader and DM Sans from Fontsource and the Lucide icons are served locally with their licenses in `static/art`.
