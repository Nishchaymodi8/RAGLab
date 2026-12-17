
from rag.models import EvaluationRun

import math
METRIC_DIRECTIONS = {
    "recall_at_k": "higher",
    "precision_at_k": "higher",
    "hit_rate_at_k": "higher",
    "mrr": "higher",
    "ndcg_at_k": "higher",
    "exact_match": "higher",
    "token_f1": "higher",
    "answer_relevance": "higher",
    "answer_correctness": "higher",
}

def compare_evaluation_runs(run_ids):
    if not isinstance(run_ids, (list, tuple)):
        raise ValueError("run_ids must be a list of evaluation run IDs.")

    if len(run_ids) < 2:
        raise ValueError("At least two evaluation runs are required.")

    if len(run_ids) != len(set(run_ids)):
        raise ValueError("Duplicate evaluation run IDs are not allowed.")

    run_ids = list(run_ids)

    runs = list(
        EvaluationRun.objects
        .filter(id__in=run_ids)
        .select_related(
            "dataset",
            "configuration",
        )
        .prefetch_related("metric_results")
    )

    if len(runs) != len(run_ids):
        raise ValueError("One or more evaluation runs were not found.")

    run_lookup = {
        run.id: run
        for run in runs
    }

    # Preserve the order requested by the caller.
    runs = [
        run_lookup[run_id]
        for run_id in run_ids
    ]

    # Only completed runs can be compared.
    for run in runs:
        if run.status != "completed":
            raise ValueError(
                f"Evaluation run {run.id} is not completed."
            )

    # All runs must use the same dataset.
    dataset_ids = {
        run.dataset_id
        for run in runs
    }

    if len(dataset_ids) != 1:
        raise ValueError(
            "Evaluation runs must belong to the same dataset."
        )


        # All runs must evaluate the same evaluation cases.
    reference_case_ids = set(
        runs[0].query_results.values_list(
            "evaluation_case_id",
            flat=True,
        )
    )

    for run in runs[1:]:
        current_case_ids = set(
            run.query_results.values_list(
                "evaluation_case_id",
                flat=True,
            )
        )

        if current_case_ids != reference_case_ids:
            raise ValueError(
                "Evaluation runs must contain the same evaluation cases."
            )
    comparison_data = []

    for run in runs:
        configuration = run.configuration

        metrics = []

        for metric in run.metric_results.all():
            metrics.append({
                "metric_name": metric.metric_name,
                "k": metric.k,
                "value": metric.value,
            })

        comparison_data.append({
            "run_id": run.id,
            "status": run.status,

            "dataset": {
                "id": run.dataset.id,
                "name": run.dataset.name,
                "version": run.dataset.version,
            },

            "configuration": {
                "strategy": configuration.strategy,
                "chunk_size": configuration.chunk_size,
                "chunk_overlap": configuration.chunk_overlap,
                "top_k": configuration.top_k,
                "embedding_model": configuration.embedding_model,
                "embedding_model_version": (
                    configuration.embedding_model_version
                ),
                "retrieval_params": configuration.retrieval_params,
            },

            "metrics": metrics,
        })

    

    return comparison_data

def analyze_metric_comparison(comparison_data):
    if len(comparison_data) < 2:
        raise ValueError(
            "At least two evaluation runs are required."
        )

    metric_groups = {}

    for run in comparison_data:
        for metric in run["metrics"]:
            key = (
                metric["metric_name"],
                metric["k"],
            )

            metric_groups.setdefault(key, {})[
                run["run_id"]
            ] = metric["value"]

    analysis = []

    for (metric_name, k), values in metric_groups.items():

        direction = METRIC_DIRECTIONS.get(metric_name)

        all_runs_present = (
            len(values) == len(comparison_data)
            and all(value is not None for value in values.values())
        )

        winner = None
        difference = None
        percentage_difference = None

        if direction and all_runs_present:
            best_value = (
                max(values.values())
                if direction == "higher"
                else min(values.values())
            )

            winners = [
                run_id
                for run_id, value in values.items()
                if math.isclose(
                    value,
                    best_value,
                    rel_tol=1e-9,
                    abs_tol=1e-12,
                )
            ]

            winner = (
                winners[0]
                if len(winners) == 1
                else "tie"
            )

            baseline = list(values.values())[0]
            comparison_value = list(values.values())[1]

            difference = comparison_value - baseline

            if baseline != 0:
                percentage_difference = (
                    difference / abs(baseline)
                ) * 100

        analysis.append({
            "metric_name": metric_name,
            "k": k,
            "direction": direction,
            "values": values,
            "difference": difference,
            "percentage_difference": percentage_difference,
            "winner": winner,
            "comparison_complete": all_runs_present,
        })

    return analysis