# RFC-001: Explainable Resume-to-Job Matching Assistant

**Author:** Muhammad Ali Ejaz | **Date:** 2026-12-05 | **Status:** Draft for review

**Goal:** For a candidate, return the best-fitting jobs with a 0-100 score that can be explained skill by skill. Target scale: 50,000 candidates, 5,000 active jobs, CPU only, no paid API keys. Budget: Stage 1 p95 < 25 ms, Stage 2 p95 < 125 ms.

---

## 1. Two-Stage Architecture

```
candidate_id -> [Normalize skills] -> Stage 1: Recall (top-100 of 5,000) -> Stage 2: Explainable re-rank -> JSON
                 taxonomy lookup      inverted index (+ vectors)             0-100 score, missing skills, tip
```

**Stage 1: fast recall (< 25 ms).** Built offline, held in memory.
- A skill inverted index maps each canonical skill to the jobs that list it, stored as a sparse matrix (about 500 skills x 5,000 jobs). Each skill is weighted by IDF so rare skills count more, and required skills count double the preferred ones.
- A request multiplies the candidate's skill vector by this matrix, which gives a score for all 5,000 jobs. `numpy.argpartition` picks the top 100 without a full sort. This takes a few milliseconds.
- Optional vector path: job embeddings (384-dim, about 8 MB) are searched by brute-force dot product, and the two rankings are merged with reciprocal rank fusion. Candidate embeddings (about 77 MB for 50,000) are computed at upload time, never inside the request.
- Closed or expired jobs are removed from the index. Stage 1 is tuned for **recall**: at least 95% of the jobs a candidate was later shortlisted for must appear in the top 100.

**Stage 2: explainable re-ranker (< 125 ms).** Scores only the 100 survivors with a transparent linear formula:

`score = 100 x (0.50 required_coverage + 0.15 preferred_coverage + 0.15 experience_fit + 0.15 semantic_similarity + 0.05 freshness)`

- `required_coverage` and `preferred_coverage` are IDF-weighted shares of the job's skills the candidate has.
- `experience_fit` is 1.0 inside the job's years range and decays linearly outside it.
- `semantic_similarity` is the embedding cosine between redacted resume text and the job text.
- `freshness` favors recently posted jobs.
- Initial weights are fit with logistic regression on the training split, negatives clipped to 0, then normalized to sum to 1. Because the model is linear, each feature's points sum exactly to the final score, so the breakdown is the real calculation, not a story told afterwards.
- A job with required coverage below 50% is capped at 49 and shown as a "stretch" role instead of being hidden. Fresh graduates still see it, with the gap explained.
- Missing skills and the upskilling tip come from rules and a tips table in the taxonomy, so there is no LLM call and no API key.

---

## 2. Canonical Skill Taxonomy

Canonical IDs are lowercase kebab-case strings. Normalization pipeline: trim, casefold, collapse punctuation and spaces, strip version suffixes (`python3` becomes `python`), exact alias lookup, then a stdlib `difflib` fuzzy match at ratio 0.9 or higher, flagged low-confidence. Unknown skills go to a review log and are never silently dropped.

| Raw variants | Canonical ID |
|---|---|
| Vue3, Vue.js, VueJS | `vue` |
| scikit-learn, sklearn, scikit learn | `scikit-learn` |
| Postgres, PostgreSQL, psql | `postgresql` |
| Node.js, NodeJS, node js | `nodejs` |
| JavaScript, JS, ECMAScript | `javascript` |
| ML, Machine Learning | `machine-learning` |
| k8s, Kubernetes | `kubernetes` |
| TensorFlow, TF | `tensorflow` |
| PyTorch, torch | `pytorch` |
| Amazon Web Services, AWS | `aws` |
| MS Excel, Excel | `excel` |
| React, ReactJS, React.js | `react` |

Ambiguous short names (for example "R", "Go") only map when another skill from the same family appears nearby.

**Mandatory vs nice-to-have.** Every job stores two separate lists, `required_skills` and `preferred_skills`, the same split used in the Week 1 generator. For free-text postings, cue phrases decide the list: "must have", "required", "X+ years" mean required; "nice to have", "bonus", "preferred" mean preferred. Ambiguous skills default to **preferred** and are flagged, so a vague posting never unfairly penalizes someone. Required skills drive 50% of the score and the 49-point cap; preferred skills add a smaller bonus and never cause a cap.

---

## 3. Explainable API Contract

`GET /v1/matches/{candidate_id}?top_k=10` returns:

```json
{
  "request_id": "req_8f3a21",
  "candidate_id": "C0042",
  "model_version": "hybrid-v0.1.0",
  "taxonomy_version": "tax-2026.12",
  "ranking_mode": "hybrid",
  "latency_ms": { "stage1": 6, "stage2": 38 },
  "results": [
    {
      "rank": 1,
      "job_id": "J017",
      "title": "Backend Developer",
      "score": 76.5,
      "matched_required": ["python", "sql", "docker"],
      "missing_required": ["fastapi"],
      "matched_preferred": ["git"],
      "missing_preferred": ["aws"],
      "score_breakdown": {
        "required_coverage":   { "value": 0.78, "weight": 0.50, "points": 39.0 },
        "preferred_coverage":  { "value": 0.50, "weight": 0.15, "points": 7.5 },
        "experience_fit":      { "value": 1.00, "weight": 0.15, "points": 15.0 },
        "semantic_similarity": { "value": 0.70, "weight": 0.15, "points": 10.5 },
        "freshness":           { "value": 0.90, "weight": 0.05, "points": 4.5 }
      },
      "upskilling_tip": "Learn FastAPI next: build a small REST API with request validation and one pytest test. It is the only required skill you are missing."
    }
  ]
}
```

Rules: `score` equals the sum of all `points`; `results` are sorted by `score` descending; errors use 404 for an unknown candidate and 422 for invalid parameters.

---

## 4. Anti-Leakage Split, Fairness & Fallback

**Chronological split.** Applications are split by `applied_at`: **Jan-Apr train, May validation, Jun test**. A random split would put June applications in training and then test on January ones, so the model would learn from the future, and the same candidates and jobs would appear on both sides. That inflates every metric and fails in production, where only past data exists. Extra rules: the IDF table and any scaler are fit on the train split only, the test set is evaluated once at the end, and we report Recall@100 (Stage 1) plus Precision@10 and NDCG@10 (Stage 2).

**Excluded proxy features.** None of these may influence the score, directly or indirectly:
- **City:** no regional ranking and no city-based stereotypes. Location is used only as an explicit hard filter when a job or candidate states an onsite or remote constraint.
- **Gender:** names, pronouns, titles (Mr/Ms) and gendered words.
- **Age:** date of birth and graduation year. Experience enters only through the job's own years range.
- **University name or tier**, plus photo, marital status, religion, nationality and father's name.

Resume text is redacted of these fields before embedding. Week 4 adds two checks: a counterfactual test (changing the city or name must not change the score), and a selection-rate audit across city groups (min/max top-k selection ratio at or above 0.8, otherwise flagged).

**Fallback if the embedding model fails to load.** At startup the model (a small local sentence-transformer) is loaded once. On failure the service stays up in `ranking_mode: "skills_only_fallback"`: Stage 1 uses the inverted index alone, `semantic_similarity` is removed, and the remaining weights are renormalized to sum to 1. The `score_breakdown` shows only the features actually used, `model_version` carries a `-skills-only` suffix, and `/health` reports "degraded" instead of "down". If the **taxonomy** fails to load, the service refuses to start, because wrong skill matching is worse than no matching.
