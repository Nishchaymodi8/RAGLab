import numpy as np

from api.services.answer_metrics_service import (
    calculate_answer_relevance,
    calculate_context_support,
    calculate_exact_match,
    calculate_token_f1,
    calculate_answer_correctness,
    generate_embedding,
)

NO_ANSWER_PHRASES = [
    "i could not find the answer in the provided documents.",
    "i could not find the answer",
    "the provided documents do not contain",
]


def is_abstained(answer):
    """
    Detect whether the generation service returned a no-answer response.
    """
    normalized_answer = (answer or "").strip().lower()

    if not normalized_answer:
        return True

    return any(
        phrase in normalized_answer
        for phrase in NO_ANSWER_PHRASES
    )


def calculate_candidate_indicators(query, answer, retrieved_chunks):
    """
    Calculate preliminary reliability indicators for one candidate answer.

    These indicators are proxies, not proof of factual correctness.
    """

    if is_abstained(answer):
        return {
            "answer_relevance": None,
            "context_support": None,
            "is_abstained": True,
        }

    retrieved_context = "\n".join(
        item["chunk"].text
        for item in (retrieved_chunks or [])
        if item.get("chunk") and item["chunk"].text
    )

    answer_relevance = calculate_answer_relevance(
        query,
        answer,
    )

    context_support = calculate_context_support(
        answer,
        retrieved_context,
    )

    return {
        "answer_relevance": answer_relevance,
        "context_support": context_support,
        "is_abstained": False,
        "has_retrieved_context": bool(retrieved_chunks),
    }

def calculate_cross_method_consistency(candidates):
    """
    Measure semantic agreement between non-abstaining candidate answers.

    Returns pairwise similarities and their average.
    This is an agreement indicator, not a correctness score.
    """

    valid_candidates = [
        candidate
        for candidate in candidates
        if candidate.get("answer")
        and not is_abstained(candidate["answer"])
    ]

    if len(valid_candidates) < 2:
        return {
            "average_similarity": None,
            "comparisons": [],
        }

    embeddings = [
        np.asarray(
            generate_embedding(candidate["answer"]),
            dtype=float,
        ).reshape(-1)
        for candidate in valid_candidates
    ]

    comparisons = []

    for i in range(len(valid_candidates)):
        for j in range(i + 1, len(valid_candidates)):
            first = embeddings[i]
            second = embeddings[j]

            denominator = (
                np.linalg.norm(first) * np.linalg.norm(second)
            )

            similarity = (
                float(np.dot(first, second) / denominator)
                if denominator > 0
                else None
            )

            comparisons.append({
                "method_a": valid_candidates[i]["method"],
                "method_b": valid_candidates[j]["method"],
                "similarity": similarity,
            })

    valid_scores = [
        item["similarity"]
        for item in comparisons
        if item["similarity"] is not None
    ]

    return {
        "average_similarity": (
            float(np.mean(valid_scores))
            if valid_scores
            else None
        ),
        "comparisons": comparisons,
    }

def compare_candidates(query, candidates):
    """
    Build a reliability comparison for all retrieval candidates.

    Each candidate must contain:
        - method
        - answer
        - retrieved_chunks
    """

    candidate_results = []

    for candidate in candidates:
        indicators = calculate_candidate_indicators(
            query=query,
            answer=candidate["answer"],
            retrieved_chunks=candidate["retrieved_chunks"],
        )

        candidate_results.append({
            "method": candidate["method"],
            "answer": candidate["answer"],
            "indicators": indicators,
        })

    consistency = calculate_cross_method_consistency(
        candidate_results
    )

    return {
        "candidates": candidate_results,
        "cross_method_consistency": consistency,
    }

def evaluate_selection_decision(
    evaluation_case,
    selected_answer=None,
    abstained=False,
):
    """
    Evaluate an answer-selection decision against a labelled
    EvaluationCase.

    This function is for offline evaluation, not runtime Chat.
    """

    answer_expected = evaluation_case.answer_expected
    expected_answer = evaluation_case.expected_answer

    # Case where the system was expected to abstain.
    if not answer_expected:
        return {
            "expected_action": "abstain",
            "actual_action": (
                "abstain" if abstained else "answer"
            ),
            "decision_correct": abstained,
            "answer_metrics": None,
        }

    # Case where the system was expected to answer.
    if abstained or not selected_answer:
        return {
            "expected_action": "answer",
            "actual_action": "abstain",
            "decision_correct": False,
            "answer_metrics": None,
        }

    answer_metrics = None

    if expected_answer:
        answer_metrics = {
            "exact_match": calculate_exact_match(
                expected_answer,
                selected_answer,
            ),
            "token_f1": calculate_token_f1(
                expected_answer,
                selected_answer,
            ),
            "answer_correctness": calculate_answer_correctness(
                expected_answer,
                selected_answer,
            ),
        }

    return {
        "expected_action": "answer",
        "actual_action": "answer",
        "decision_correct": True,
        "answer_metrics": answer_metrics,
    }

def calculate_selection_performance(evaluation_results):
    """
    Aggregate offline answer/abstention decisions.

    Each result must contain:
        - expected_action
        - actual_action
        - decision_correct
    """

    total = len(evaluation_results)

    if total == 0:
        return {
            "total_cases": 0,
            "decision_accuracy": None,
            "correct_answers": 0,
            "correct_abstentions": 0,
            "false_answers": 0,
            "false_abstentions": 0,
            "abstention_precision": None,
            "abstention_recall": None,
        }

    correct_answers = 0
    correct_abstentions = 0
    false_answers = 0
    false_abstentions = 0

    for result in evaluation_results:
        expected = result["expected_action"]
        actual = result["actual_action"]

        if expected == "answer" and actual == "answer":
            correct_answers += 1

        elif expected == "abstain" and actual == "abstain":
            correct_abstentions += 1

        elif expected == "abstain" and actual == "answer":
            false_answers += 1

        elif expected == "answer" and actual == "abstain":
            false_abstentions += 1

    correct_decisions = (
        correct_answers + correct_abstentions
    )

    predicted_abstentions = (
        correct_abstentions + false_abstentions
    )

    expected_abstentions = (
        correct_abstentions + false_answers
    )

    return {
        "total_cases": total,

        "decision_accuracy": (
            correct_decisions / total
        ),

        "correct_answers": correct_answers,
        "correct_abstentions": correct_abstentions,

        "false_answers": false_answers,
        "false_abstentions": false_abstentions,

        "abstention_precision": (
            correct_abstentions / predicted_abstentions
            if predicted_abstentions
            else None
        ),

        "abstention_recall": (
            correct_abstentions / expected_abstentions
            if expected_abstentions
            else None
        ),
    }

def evaluate_candidates_for_case(evaluation_case, candidates):
    """
    Evaluate all candidate answers against one labelled
    EvaluationCase.

    This is an offline calibration function.
    """

    results = []

    for candidate in candidates:
        answer = candidate["answer"]
        abstained = is_abstained(answer)

        decision = evaluate_selection_decision(
            evaluation_case=evaluation_case,
            selected_answer=answer,
            abstained=abstained,
        )

        results.append({
            "method": candidate["method"],
            "decision_evaluation": decision,
            "candidate_indicators": calculate_candidate_indicators(
                query=evaluation_case.question,
                answer=answer,
                retrieved_chunks=candidate.get(
                    "retrieved_chunks", []
                ),
            ),
        })

    return {
        "evaluation_case_id": evaluation_case.id,
        "answer_expected": evaluation_case.answer_expected,
        "results": results,
    }