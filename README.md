# FactNest

[Latest evaluation and reproducible measurements](reports/RELEASE.md) · [Live verification record](reports/hosted-release.json) · [Earlier experiments](reports/VALIDATION.md)

Try **Python** for a clarification, then **Moon** with **Require independent publisher support** enabled. Generate, inspect the publisher link, then fetch with the same setting. An unsupported topic can return no matches. Standard mode uses Wikipedia and the optional review button.

[Four-page design note](FactNest-design.pdf) · [API walkthrough](FactNest-demo.mp4) · [Measured evaluation](reports/EVALUATION.md) · [Ten-topic sample](reports/ten-topics.jsonl) · [Hard-case JSONL](reports/current.jsonl) · [Topic manifest](reports/extract-runs.json)

[Open the reviewer demo](https://factnest-adiiva.vercel.app) · [API documentation](https://factnest-adiiva.vercel.app/docs) · [Benchmark data](reports/summary.json) · [Large local load test](reports/peak-volume.json)

Choose **Generate → Saturn**. Inspect an evidence card, then open Rejected to see why candidates failed. Available shows the ten highest-ranked active results, including saved claims. Rejected describes this specific run, including candidates already in the catalogue. Run JSON opens the complete snapshot at GET /runs/{id}. Choose **Fetch as reader**, fetch twice and click **New reader**. Try **Mercury** for disambiguation or **Zorvathia** for abstention. Use invented reader IDs only.

**Live AI review** — Generate Volcano and select **Cross-check with AI** on a kept card. The server retrieves up to three related sentences in another Wikipedia edition, ignores exact copies and runs MobileBERT MNLI on demand. It displays the strongest passage, support score, quantity check and source link. An inconclusive result leaves the original catalogue decision unchanged. The two editions can share sources.

The [54-claim cross-check](reports/corroboration.json) found 3 supported matches, 43 inconclusive results and 8 without a related passage. All 3 matches also passed the separate Gemma support check. The other 51 cannot be treated as false claims. Review is deliberately optional and stays off the fetch path.

The public service selects exact source sentences with automated filters. It uses Vercel, FastAPI and Neon PostgreSQL. The local experiment also tests two Ollama generators with an ONNX verifier. The optional AI checker runs within the Vercel function. The demo does not call a developer laptop or a paid API. This is a research prototype for adult reviewers. Neither source matching nor an automated judge guarantees truth or child safety.

## Checks and limitations

Run the test suite from a fresh checkout. It uses disposable SQLite databases and saved fixtures. The [QA notes](reports/QA.md) describe the separate PostgreSQL and browser checks. Cloud hosting, Ollama model downloads and AI review require network access. The free deployment remains a reviewer prototype, with heuristic age, safety and interest checks. The original timing and label data are retained even when updated rules change the publication decision.

## Run locally

Use Python 3.12. SQLite is the default. For PostgreSQL set DATABASE_URL or run `docker compose up --build`. The Docker path requires a running daemon and has not been exercised on this machine.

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

OpenAI Codex assisted with planning, architecture, code, tests, deployment, automated experiments, documentation and the API walkthrough. Candidate decisions and evaluation labels are generated programmatically. No manual fact labels were supplied.
