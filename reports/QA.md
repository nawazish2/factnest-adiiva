# Release checks • 1 January 2027

See the [latest measurements and changes](RELEASE.md) for the updated prototype. Earlier results below retain their original scope.

## Reproduce locally

Run `python -m pytest -q` from the repository root after installing the dependencies listed in the README. The release suite includes regression, performance-index and evidence tests. Test discovery overrides the database URL and uses temporary storage. These tests do not contact a hosted database or assign manual fact labels.

| Area | Reproduced problem | Change and check |
|---|---|---|
| Repeat generation | A second Volcano run promoted two previously out-of-range candidates. Mercury planet and element had the same problem. | Rank the input pool before applying catalogue novelty. Eight topics now produce the same ordered available IDs across two runs in an isolated catalogue. |
| Search | Common spelling variants and plural topics could resolve to a missing article. | Normalize aliases, common nouns and the leading article. Verified six ordinary source lookups and one unknown topic. General entity disambiguation remains limited. |
| Source attribution | A first name alone could pass for a full multiword topic. | Require the full entity name except for defined aliases and disambiguation suffixes. Reject incomplete or invalid structured model responses. |
| Novelty | High word overlap could merge claims with different numbers. | Compare recognized quantities before accepting lexical similarity. A contradiction still requires a separate truth check. |
| Concurrent fetches | Two PostgreSQL transactions could compete for the same page, leaving one empty even with more facts available. | Serialize reservations per reader inside the transaction. Three concurrent staging requests for two items each returned six distinct IDs. |
| Reader controls | The browser retained a redundant ID list and did not offer ages 7, 10 or 11. | Use database history, offer all ages from 6 through 12 and reset displayed results on input changes. Browser checks covered generation, available results, the audit link, fetching and switching readers. |
| Audit | Previously the interface could say zero kept while showing saved facts. | Available counts active records. Added and Rejected describe the current generation attempt. GET /runs/{id} returns that attempt's original candidates and usage. Historical audit data may include later withdrawals. |
| Reports | Empty experiments could divide by zero or index missing percentile samples. | Show unavailable values. Validate the original benchmark summaries against their JSONL files, plus the ten-topic manifests, evidence, reasons and required marker. |

## Evidence and boundaries

- The hosted AI review returned a support score of 0.9796 on the selected Volcano example. This is a functional test of a known match. It does not measure accuracy.
- The [public smoke test](../live_smoke.py) on 1 January made 12 sequential fetches across three test readers. No ID recurred for a given reader. Server times ranged from 8.374 to 14.397 ms in the final run. These sequential requests do not establish peak latency. [Prior measurements](hosted.json) include an 84.435 ms request.
- The [load test](load.json) is from the previous local SQLite build. The later PostgreSQL reader lock, validation changes and deployment latency require a fresh isolated load study before relying on that benchmark for capacity.
- The [evaluation](EVALUATION.md) preserves original model results. A replay keeps the original audit labels and time allocation. The newer [validation addendum](VALIDATION.md) reports two successful local peak tests. The all-in cost constraint is still unproven.
- Docker Compose started after one retry. A second build of the final revision passed the health check and returned Saturn results on PostgreSQL. The [PostgreSQL and contention trials](FOLLOWUP.md) record successful and failed runs.
- The [walkthrough](DEMO.md) uses a fresh local catalogue. Saturn produced 14 candidates, ten published facts and four rejections. Two fetches for one reader yielded six distinct IDs. The public catalogue may already contain saved facts.
- At 320 pixels wide the target table fit its 248-pixel container without horizontal scrolling. Changing device life from 6,000 to 2,000 hours updated both fresh-source figures from $0.0037507 to $0.0111926 per 1,000 kept facts. These are local allocations.
- [Browser checks](../tests/browser.cjs) exercised a clean local Saturn run, evidence, rejections, two reader fetches, history grouping, Mercury choices, an empty fetch, the cost calculator and four evaluation views at 320, 375, 768, 1024 and 1440 pixels. The five-width check measured document overflow. It is not a screen-reader audit.

## Repeat the browser checks

Use a fresh temporary database for each run. In one terminal with the development environment active, run the following commands.

```sh
export FACT_HOME="$(mktemp -d)"
DATABASE_URL="sqlite:///$FACT_HOME/ui.db" VERCEL=1 python -m uvicorn main:app --host 127.0.0.1 --port 18462
```

In another terminal at the repository root, run the following commands. The test uses Chromium and a fixed loopback address.

```sh
TOOLS="$(mktemp -d)"
npm install --prefix "$TOOLS" playwright
"$TOOLS/node_modules/.bin/playwright" install chromium --only-shell
PLAYWRIGHT_PATH="$TOOLS/node_modules/playwright" node tests/browser.cjs
```
