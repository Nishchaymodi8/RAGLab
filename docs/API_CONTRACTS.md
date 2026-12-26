# API Contracts

## Compare evaluation runs

`POST /api/evaluation-runs/compare/`

Requires an authenticated user. Compare at least two completed evaluation runs
from the same dataset, where each run evaluated the same cases.

Request body:

```json
{
  "run_ids": [12, 15]
}
```

The response contains the selected runs in the request order and an `analysis`
array grouped by metric name and `k`:

```json
{
  "runs": [
    {
      "run_id": 12,
      "status": "completed",
      "dataset": {
        "id": 3,
        "name": "Example",
        "version": "1.0"
      },
      "configuration": {
        "strategy": "hybrid",
        "chunk_size": 500,
        "chunk_overlap": 50,
        "top_k": 5,
        "embedding_model": "example-model",
        "embedding_model_version": "1",
        "retrieval_params": {}
      },
      "metrics": [
        {
          "metric_name": "recall_at_k",
          "k": 5,
          "value": 0.8
        }
      ]
    },
    {
      "run_id": 15,
      "status": "completed",
      "dataset": {
        "id": 3,
        "name": "Example",
        "version": "1.0"
      },
      "configuration": {
        "strategy": "semantic",
        "chunk_size": 500,
        "chunk_overlap": 50,
        "top_k": 5,
        "embedding_model": "example-model",
        "embedding_model_version": "1",
        "retrieval_params": {}
      },
      "metrics": [
        {
          "metric_name": "recall_at_k",
          "k": 5,
          "value": 0.6
        }
      ]
    }
  ],
  "analysis": [
    {
      "metric_name": "recall_at_k",
      "k": 5,
      "direction": "higher",
      "values": {
        "12": 0.8,
        "15": 0.6
      },
      "difference": -0.2,
      "percentage_difference": -25.0,
      "winner": 12,
      "comparison_complete": true
    }
  ]
}
```

For `difference` and `percentage_difference`, the first requested run is the
baseline and the second requested run is compared against it. `winner` is the
run ID with the best value, `"tie"` when the best values are equal, or `null`
when the metric cannot be compared.

Invalid input, missing runs, incomplete runs, or runs with different datasets
or evaluation cases return `400 Bad Request`. Missing or duplicate IDs in the
request are rejected. Unauthenticated requests are rejected.

## Create and inspect evaluation runs

All evaluation-run endpoints require authentication.

### Start a run

`POST /api/evaluation-runs/`

The request creates a run and queues its evaluation in a background worker.
The dataset must contain at least one evaluation case.

```json
{
  "dataset_id": 3,
  "configuration": {
    "strategy": "hybrid",
    "chunk_size": 500,
    "chunk_overlap": 50,
    "top_k": 5,
    "embedding_model": "all-MiniLM-L6-v2",
    "embedding_model_version": "",
    "retrieval_params": {
      "rerank": false,
      "lexical_engine": "bm25"
    }
  }
}
```

Supported strategies are `semantic`, `lexical`, and `hybrid`. `top_k` must be
between 1 and 50. `lexical_engine` may be `bm25` or `postgres_fts`, and
`rerank` must be a boolean.

The endpoint returns `202 Accepted` with the newly created run, initially in
`pending` state. Evaluation runs transition through `pending`, `running`, and
then `completed` or `failed`. Poll the list or detail endpoint to observe the
current state and results.

### List runs

`GET /api/evaluation-runs/`

Returns runs newest-first, including their dataset, configuration, status, and
aggregate metrics.

### Get a run and its results

`GET /api/evaluation-runs/{id}/`

Returns the run summary plus per-case answers, retrieval latency, retrieved
passages, and failure diagnoses when available. A missing run returns
`404 Not Found`.

The current background worker is an in-process, single-worker executor. A
server restart can interrupt queued work; this lightweight approach avoids
adding queue infrastructure during the current development phase.

## Query RAG (Multi-Strategy Reliable Selection)

`POST /api/rag/`

Requires an authenticated user. Runs all four retrieval strategies (`Semantic`, `BM25`, `PostgreSQL FTS`, `Hybrid + Reranking`), scores each candidate answer, rejects unreliable candidates, and either selects the highest-scoring reliable answer or abstains if all candidates fail.

Request body:

```json
{
  "query": "Who is Krishna?",
  "top_k": 5,
  "mode": "reliable"
}

query (string, required): User question.

top_k (integer, optional, default 5): Number of chunks to retrieve per strategy. Must be greater than 0.

mode (string, optional, default "reliable"): Set to "reliable" for the four-method selection and abstention pipeline, or "single" to fall back to a single retrieval strategy (strategy and rerank apply only in "single" mode).

Response (200 OK — answered):
{
  "query": "Who is Krishna?",
  "abstained": false,
  "status": "answered",
  "selected_method": "Hybrid + Reranking",
  "selected_answer": "...",
  "answer": "...",
  "selected_score": 0.78,
  "sources": [
    {
      "chunk_id": 42,
      "document": "English_Mahabharat.txt",
      "rank": 1,
      "score": 0.85,
      "text": "..."
    }
  ],
  "failure_summary": null,
  "cross_method_consistency": {
    "average_similarity": 0.81,
    "comparisons": []
  },
  "candidates": [
    {
      "method": "Hybrid + Reranking",
      "answer": "...",
      "has_retrieved_context": true,
      "answer_relevance": 0.79,
      "context_support": 0.82,
      "peer_consistency": 0.81,
      "composite_score": 0.78,
      "is_reliable": true,
      "failure_reasons": []
    }
  ]
}
When all four candidates fail reliability checks, status is "refused", abstained is true, selected_method is null, selected_score is 0.0, sources is [], failure_summary is "all_candidates_unreliable", and answer / selected_answer returns "I could not find the answer in the provided documents.".

Empty queries or invalid top_k values return 400 Bad Request

## POST /api/calibration/ (confirm exact route in backend/api/urls.py)

Requires an authenticated user. Executes all four retrieval strategies across every evaluation case in a dataset to measure per-method reliability indicators, decision performance, and end-to-end selection pipeline performance.

Request body:
{
  "dataset_id": 1,
  "top_k": 5
}
dataset_id (integer, required): ID of the target Dataset.

top_k (integer, optional, default 5): Number of chunks to retrieve per strategy (1 to 50).

Response (200 OK):

dataset_id, dataset_name, total_evaluation_cases

methods: Per-method decision_performance (decision_accuracy, correct_answers, correct_abstentions, false_answers, false_abstentions, abstention_precision, abstention_recall) and average_metrics (answer_relevance, context_support, and reference metrics when expected answers exist).

pipeline_performance: Same decision-performance summary evaluated on the final answer selected (or refused) by select_best_answer().

case_results: Per-case breakdown of all four candidates and the pipeline decision.

Invalid dataset_id or top_k returns 400 Bad Request. A missing dataset returns 404 Not Found.