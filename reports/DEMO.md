# FactNest walkthrough

[Watch the video](../FactNest-demo.mp4) · [Open the app](https://factnest-adiiva.vercel.app/)

This captioned edit follows a local run from an empty catalogue. Shared deployments can show previously saved facts. Timings in the interface come from the app or its saved reports. The video cuts between actions.

| Start | Step | Caption |
|---|---|---|
| 0:00 | Explore | How does a sentence about Saturn become a fact a reader can fetch? |
| 0:04 | Explore | Choose Saturn to run the pipeline on a saved source article. |
| 0:09 | Generate | FactNest checked 14 candidate sentences. Ten passed and entered the catalogue. |
| 0:15 | Evidence | The Pioneer 11 sentence links to its source and passes all seven automated checks. |
| 0:23 | Decision | Open the decision trace to follow the source, checks and publication outcome. |
| 0:28 | Rejections | Look at the second entry. The unit g/cm may have lost an exponent, so the filter held it back. |
| 0:36 | Catalogue | Fetch as reader returns the three highest-ranked eligible facts for this reader. |
| 0:44 | Catalogue | Fetch next keeps the same reader ID and returns three different facts. |
| 0:50 | History | The catalogue now records six distinct Saturn fact IDs for this reader. |
| 0:55 | Ambiguity | What happens when a topic has several meanings? |
| 0:59 | Ambiguity | Mercury needs a choice before generation can start. Pick the planet, element or mythological figure. |
| 1:05 | Cross-check | Require independent sources adds an eighth check. Two of 56 Moon candidates passed, with links to NASA. |
| 1:14 | Evaluation | An automated judge found support and safe wording in 67 of 69 kept facts. It flagged 96 missed candidates. |
| 1:22 | Models | On a separate benchmark, extraction kept 54 facts in under a second. Qwen had higher recall. |
| 1:30 | Load test | The isolated local test reached 2,100 requests per second. The full 50 million facts remain a design target. |
| 1:38 | Cost | The local estimate includes rejected work and spreads device cost over 6,000 active hours. |
| 1:44 | Cost | At 2,000 hours the cost rises. Hosting and initial downloads still need separate accounting. |
| 1:51 | Projection | At three million keeps per month, $300 in extra monthly costs adds $0.10 per thousand. |
| 1:58 | Coverage | Across 120 titles, a second retrieval pass increased coverage from 43 to 74. Only 16 had cross-edition support. |
| 2:06 | Rewriting | Six of 48 rewrites passed automated review. They remain outside the published catalogue. |
| 2:13 | PostgreSQL | All three local PostgreSQL trials at 300 requests per second finished without errors. |
| 2:20 | Contention | With four inference workers, 6,870 fetches timed out. Run batch inference on separate capacity. |
| 2:28 | Try it | Choose a topic and fetch your own results at factnest-adiiva.vercel.app |
