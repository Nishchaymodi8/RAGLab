import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen3.5:4b"


def generate_run_insights(evaluation_run):
    config = evaluation_run.configuration
    metrics = list(evaluation_run.metric_results.all())
    query_results = list(
        evaluation_run.query_results.select_related("failure_diagnosis").all()
    )

    # 1. Summarize saved metrics
    if metrics:
        metrics_lines = [
            f"- {m.metric_name}{f'@{m.k}' if m.k else ''}: {m.value:.4f}"
            for m in metrics
        ]
        metrics_text = "\n".join(metrics_lines)
    else:
        metrics_text = "- No metrics recorded."

    # 2. Count failure diagnoses across all evaluated cases
    diagnosis_counts = {}
    for qr in query_results:
        if hasattr(qr, "failure_diagnosis") and qr.failure_diagnosis:
            ftype = qr.failure_diagnosis.failure_type
            diagnosis_counts[ftype] = diagnosis_counts.get(ftype, 0) + 1

    if diagnosis_counts:
        diagnosis_text = "\n".join(
            f"- {ftype}: {count} case(s)"
            for ftype, count in diagnosis_counts.items()
        )
    else:
        diagnosis_text = "- No diagnoses recorded."

    # 3. Build a clear prompt for Ollama
    prompt = f"""You are a RAG engineering assistant analyzing an evaluation run.

Run Configuration:
- Dataset: {evaluation_run.dataset.name} (v{evaluation_run.dataset.version})
- Strategy: {config.strategy}
- Top K: {config.top_k}
- Retrieval Params: {config.retrieval_params}
- Total Cases Evaluated: {len(query_results)}

Metrics:
{metrics_text}

Failure Diagnoses:
{diagnosis_text}

Write a concise, practical analysis with these exact 3 short sections:
1. **What worked well** (1-2 sentences)
2. **Main bottleneck** (1-2 sentences)
3. **Recommended next experiments** (2-3 short bullet points, e.g. trying hybrid retrieval, enabling reranking, adjusting top_k, or reviewing ground-truth annotations)

Keep it clear, grounded in the numbers above, and under 180 words.
"""

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.2,
                "num_predict": 300,
            },
        },
        timeout=600,
    )
    response.raise_for_status()

    data = response.json()
    return data["response"].strip()