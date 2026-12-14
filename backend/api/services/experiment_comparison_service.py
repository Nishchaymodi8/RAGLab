
from rag.models import EvaluationRun


def compare_evaluation_runs(run_ids):
    if not isinstance(run_ids, (list, tuple)):
        raise ValueError("run_ids must be a list of evaluation run IDs.")

    run_ids = list(dict.fromkeys(run_ids))

    if len(run_ids) < 2:
        raise ValueError("At least two evaluation runs are required.")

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
