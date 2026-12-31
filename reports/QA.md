# Release checks • 31 December 2026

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
- The latest signed-out PostgreSQL check made 12 sequential fetches across three test readers. No ID recurred for a given reader. Server times ranged from 8.829 to 13.88 ms. The earlier run included an 84.435 ms request. See [both measurements](hosted.json).
- The [load test](load.json) is from the previous local SQLite build. The later PostgreSQL reader lock, validation changes and deployment latency require a fresh isolated load study before relying on that benchmark for capacity.
- The [evaluation](EVALUATION.md) preserves original model results. A replay keeps the original audit labels and time allocation. The newer [validation addendum](VALIDATION.md) reports two successful local peak tests. The all-in cost constraint is still unproven.
- Docker Compose configuration was validated. Container startup was not tested. The updated video combines a fresh local Saturn run with captured public publisher reviews and the isolated peak test. It uses captions and API records. The public catalogue may already contain facts from earlier runs.
