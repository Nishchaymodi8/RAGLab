from api.services.answer_metrics_service import (
    calculate_answer_relevance,
    calculate_context_support,
)
from api.services.answer_reliability_service import (
    is_abstained,
    calculate_cross_method_consistency,
)
from api.services.rag_service import run_all_candidates

REFUSAL_MESSAGE = "I could not find the answer in the provided documents."

# Default uncalibrated thresholds (can be overridden by Nishchay's calibration service)
DEFAULT_MIN_CONTEXT_SUPPORT = 0.30
DEFAULT_MIN_ANSWER_RELEVANCE = 0.30

# Default weights for composite reliability score
DEFAULT_WEIGHTS = {
    "context_support": 0.45,
    "answer_relevance": 0.35,
    "peer_consistency": 0.20,
}


def _get_peer_consistency_map(consistency_result):
    """
    Build a mapping of {method_name: average_similarity_with_other_methods}
    from calculate_cross_method_consistency() output.
    """
    buckets = {}

    for comp in (consistency_result or {}).get("comparisons", []):
        sim = comp.get("similarity")
        if sim is None:
            continue

        method_a = comp["method_a"]
        method_b = comp["method_b"]

        buckets.setdefault(method_a, []).append(sim)
        buckets.setdefault(method_b, []).append(sim)

    return {
        method: sum(scores) / len(scores)
        for method, scores in buckets.items()
        if scores
    }


def _compute_composite_score(
    answer_relevance,
    context_support,
    peer_consistency,
    weights,
):
    """
    Compute a weighted average over all available (non-None) indicators.
    """
    available = {
        "answer_relevance": answer_relevance,
        "context_support": context_support,
        "peer_consistency": peer_consistency,
    }

    weighted_sum = 0.0
    total_weight = 0.0

    for key, value in available.items():
        if value is not None:
            w = weights.get(key, 0.0)
            weighted_sum += w * value
            total_weight += w

    if total_weight == 0.0:
        return 0.0

    return round(weighted_sum / total_weight, 4)


def _evaluate_candidate_failure(
    answer,
    has_context,
    answer_relevance,
    context_support,
    min_answer_relevance,
    min_context_support,
):
    """
    Return a list of failure reasons for one candidate.
    An empty list means the candidate passed all runtime checks.
    """
    reasons = []

    if is_abstained(answer):
        reasons.append("candidate_abstained")
        return reasons

    if not has_context:
        reasons.append("no_retrieved_context")

    if context_support is None or context_support < min_context_support:
        reasons.append("low_context_support")

    if answer_relevance is None or answer_relevance < min_answer_relevance:
        reasons.append("low_answer_relevance")

    return reasons


def select_best_answer(
    query,
    candidates,
    consistency=None,
    min_context_support=DEFAULT_MIN_CONTEXT_SUPPORT,
    min_answer_relevance=DEFAULT_MIN_ANSWER_RELEVANCE,
    weights=None,
):
    """
    #5 Select the most reliable answer from candidate strategies,
    #7 Refuse when all candidates are unreliable.

    Each item in `candidates` must have:
        - method (str)
        - answer (str)
        - retrieved_chunks (list)
    """
    active_weights = weights or DEFAULT_WEIGHTS

    if consistency is None:
        consistency = calculate_cross_method_consistency(candidates)

    peer_map = _get_peer_consistency_map(consistency)

    evaluated_candidates = []
    passing_candidates = []

    for candidate in candidates:
        method = candidate["method"]
        answer = candidate.get("answer", "")
        retrieved_chunks = candidate.get("retrieved_chunks") or []
        has_context = bool(retrieved_chunks)

        if is_abstained(answer):
            answer_relevance = None
            context_support = None
        else:
            retrieved_context = "\n".join(
                item["chunk"].text
                for item in retrieved_chunks
                if item.get("chunk") and item["chunk"].text
            )
            answer_relevance = calculate_answer_relevance(query, answer)
            context_support = calculate_context_support(answer, retrieved_context)

        peer_consistency = peer_map.get(method)

        failure_reasons = _evaluate_candidate_failure(
            answer=answer,
            has_context=has_context,
            answer_relevance=answer_relevance,
            context_support=context_support,
            min_answer_relevance=min_answer_relevance,
            min_context_support=min_context_support,
        )

        composite_score = _compute_composite_score(
            answer_relevance=answer_relevance,
            context_support=context_support,
            peer_consistency=peer_consistency,
            weights=active_weights,
        )

        entry = {
            "method": method,
            "answer": answer,
            "retrieved_chunks": retrieved_chunks,
            "has_retrieved_context": has_context,
            "answer_relevance": (
                round(answer_relevance, 4) if answer_relevance is not None else None
            ),
            "context_support": (
                round(context_support, 4) if context_support is not None else None
            ),
            "peer_consistency": (
                round(peer_consistency, 4) if peer_consistency is not None else None
            ),
            "composite_score": composite_score,
            "is_reliable": len(failure_reasons) == 0,
            "failure_reasons": failure_reasons,
        }

        evaluated_candidates.append(entry)

        if entry["is_reliable"]:
            passing_candidates.append(entry)

    # Sort all evaluated candidates highest composite_score first
    evaluated_candidates.sort(
        key=lambda c: c["composite_score"],
        reverse=True,
    )
    serializable_candidates = [
        {k: v for k, v in c.items() if k != "retrieved_chunks"}
        for c in evaluated_candidates
    ]
    # #7: All candidates failed -> abstain / refuse
    if not passing_candidates:
        return {
            "query": query,
            "abstained": True,
            "status": "refused",
            "selected_method": None,
            "selected_answer": REFUSAL_MESSAGE,
            "selected_score": 0.0,
            "sources": [],
            "failure_summary": "all_candidates_unreliable",
            "cross_method_consistency": consistency,
            "candidates": serializable_candidates,
        }

    # #5: Pick the highest-scoring reliable candidate
    winner = max(passing_candidates, key=lambda c: c["composite_score"])
    
    sources = []
    for item in winner["retrieved_chunks"]:
        chunk = item.get("chunk")
        if not chunk:
            continue
        sources.append({
            "chunk_id": chunk.id,
            "document": chunk.document_version.document.source_name,
            "rank": len(sources) + 1,
            "score": item.get("score"),
            "text": chunk.text,
        })

    return {
        "query": query,
        "abstained": False,
        "status": "answered",
        "selected_method": winner["method"],
        "selected_answer": winner["answer"],
        "selected_score": winner["composite_score"],
        "sources": sources,
        "failure_summary": None,
        "cross_method_consistency": consistency,
        "candidates": serializable_candidates,
    }


def run_reliable_rag(
    query,
    top_k=5,
    min_context_support=DEFAULT_MIN_CONTEXT_SUPPORT,
    min_answer_relevance=DEFAULT_MIN_ANSWER_RELEVANCE,
    weights=None,
):
    """
    End-to-end runtime pipeline:
    1. Run all 4 retrieval + generation strategies via run_all_candidates().
    2. Score, filter failures (#7), and select the most reliable answer (#5).
    """
    result = run_all_candidates(query=query, top_k=top_k)

    return select_best_answer(
        query=query,
        candidates=result["candidates"],
        consistency=result["comparison"].get("cross_method_consistency"),
        min_context_support=min_context_support,
        min_answer_relevance=min_answer_relevance,
        weights=weights,
    )