
import json
import requests

from rag.models import EvaluationRun

from api.services.experiment_comparison_service import (
    compare_evaluation_runs,
    analyze_metric_comparison,
)


OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen3.5:4b"


def collect_run_evidence(run_ids):
    runs = (
        EvaluationRun.objects
        .filter(id__in=run_ids)
        .select_related("dataset", "configuration")
        .prefetch_related(
            "metric_results",
            "query_results__evaluation_case",
            "query_results__failure_diagnosis",
        )
    )

    run_lookup = {run.id: run for run in runs}

    if len(run_lookup) != len(run_ids):
        raise ValueError("One or more evaluation runs were not found.")

    evidence = []

    for run_id in run_ids:
        run = run_lookup[run_id]

        if run.status != "completed":
            raise ValueError(
                f"Evaluation run {run_id} is not completed."
            )

        query_results = list(run.query_results.all())

        failure_counts = {}
        query_examples = []

        # Count failures across ALL evaluated queries.
        for result in query_results:
            diagnosis = getattr(result, "failure_diagnosis", None)

            if diagnosis:
                failure_type = diagnosis.failure_type
                failure_counts[failure_type] = (
                    failure_counts.get(failure_type, 0) + 1
                )

        # Send only two compact examples per run to Ollama.
        for result in query_results[:2]:
            diagnosis = getattr(result, "failure_diagnosis", None)

            diagnosis_data = None

            if diagnosis:
                diagnosis_data = {
                    "failure_type": diagnosis.failure_type,
                    "severity": diagnosis.severity,
                    "reason": diagnosis.reason[:200],
                }

            query_examples.append({
                "question": result.evaluation_case.question[:200],
                "expected_answer": (
                    result.evaluation_case.expected_answer[:200]
                ),
                "generated_answer": (
                    result.generated_answer[:300]
                ),
                "retrieved_count": result.retrieved_count,
                "diagnosis": diagnosis_data,
            })

        metrics = [
            {
                "metric_name": metric.metric_name,
                "k": metric.k,
                "value": metric.value,
            }
            for metric in run.metric_results.all()
        ]

        evidence.append({
            "run_id": run.id,
            "dataset": {
                "name": run.dataset.name,
                "version": run.dataset.version,
            },
            "configuration": {
                "strategy": run.configuration.strategy,
                "chunk_size": run.configuration.chunk_size,
                "chunk_overlap": run.configuration.chunk_overlap,
                "top_k": run.configuration.top_k,
                "embedding_model": run.configuration.embedding_model,
                "embedding_model_version": (
                    run.configuration.embedding_model_version
                ),
                "retrieval_params": run.configuration.retrieval_params,
            },
            "total_queries": len(query_results),
            "metrics": metrics,
            "failure_counts": failure_counts,
            "query_results": query_examples,
        })

    return evidence



def build_insights_prompt(evidence, comparison=None):
    return f"""
You are an AI evaluation analyst for RAGLab.

Analyze the supplied RAG evaluation evidence.

STRICT RULES:
- Use only the supplied evidence.
- Never invent metrics, results, causes, or experimental outcomes.
- Distinguish measured results from possible explanations.
- Do not describe semantic similarity metrics as factual verification.
- If evaluation evidence is incomplete, explicitly mention the limitation.
- Do not recommend changes unsupported by the evidence.
- Do not calculate replacement metrics. Interpret the supplied metrics.
- Keep recommendations practical and specific.

Return valid JSON only, using this exact structure:

{{
    "summary": "Overall evaluation summary",
    "performance_analysis": [
        {{
            "title": "Finding title",
            "observation": "What the evidence shows",
            "interpretation": "What it may mean"
        }}
    ],
    "failure_analysis": [
        {{
            "failure_type": "Failure category",
            "observation": "Evidence from diagnosis",
            "impact": "Potential impact"
        }}
    ],
    "experiment_insights": [
        {{
            "title": "Comparison finding",
            "observation": "What the comparison shows",
            "interpretation": "What it may indicate"
        }}
    ],
    "recommendations": [
        {{
            "title": "Recommendation",
            "reason": "Evidence supporting the recommendation",
            "priority": "high, medium, or low"
        }}
    ]
}}

For a single evaluation run, experiment_insights may be an empty array.

Evaluation evidence:
{json.dumps(evidence, indent=2)}

Experiment comparison:
{json.dumps(comparison, indent=2) if comparison else "Not applicable."}

Generate the report now.
"""


def generate_ai_insights(evidence, comparison=None):
    prompt = build_insights_prompt(
        evidence,
        comparison,
    )

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "format": "json",
            "options": {
                "temperature": 0.2,
                "num_predict": 1000,
                "num_ctx": 8192,
            },
        },
        timeout=600,
    )

    if not response.ok:
        raise ValueError(
            f"Ollama Error ({response.status_code}): {response.text}"
        )

    data = response.json()
    generated_text = data.get("response", "").strip()

    if not generated_text:
        raise ValueError("Ollama returned an empty AI insights response.")

    try:
        insights = json.loads(generated_text)
    except json.JSONDecodeError as error:
        raise ValueError(
            "Ollama returned an invalid JSON insights report."
        ) from error

    return insights


def run_ai_insights(run_ids):
    if not isinstance(run_ids, (list, tuple)):
        raise ValueError("run_ids must be a list.")

    if not run_ids:
        raise ValueError("At least one evaluation run is required.")

    if len(run_ids) != len(set(run_ids)):
        raise ValueError("Duplicate evaluation run IDs are not allowed.")

    evidence = collect_run_evidence(run_ids)

    comparison = None

    if len(run_ids) >= 2:
        comparison_data = compare_evaluation_runs(run_ids)

        comparison = {
            "runs": comparison_data,
            "analysis": analyze_metric_comparison(comparison_data),
        }

    insights = generate_ai_insights(
        evidence,
        comparison,
    )

    return {
        "run_ids": list(run_ids),
        "insights": insights,
    }
