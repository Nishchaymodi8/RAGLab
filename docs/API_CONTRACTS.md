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
