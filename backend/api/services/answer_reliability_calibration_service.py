from collections import defaultdict
from statistics import mean

from api.services.rag_service import run_all_candidates
from api.services.answer_selection_service import select_best_answer
from api.services.answer_reliability_service import evaluate_selection_decision

from api.services.answer_reliability_service import (
    evaluate_candidates_for_case,
    calculate_selection_performance,
)


def _average(values):
    valid_values = [
        float(value)
        for value in values
        if value is not None
    ]

    return (
        round(mean(valid_values), 4)
        if valid_values
        else None
    )


def run_dataset_calibration(dataset, top_k=5):
    """
    Execute all four retrieval strategies across every
    evaluation case in a dataset.

    This is an offline calibration process.
    It does not select a winning answer or apply a threshold.
    """

    evaluation_cases = (
        dataset.evaluation_cases
        .all()
        .order_by("id")
    )

    case_results = []
    pipeline_decisions=[]

    method_decisions = defaultdict(list)
    method_metrics = defaultdict(
        lambda: defaultdict(list)
    )

    for evaluation_case in evaluation_cases:

        # Generate candidates using all four methods.
        candidate_run = run_all_candidates(
            query=evaluation_case.question,
            top_k=top_k,
        )

        candidates = candidate_run["candidates"]

        # Evaluate each candidate against the labelled case.
        evaluation = evaluate_candidates_for_case(
            evaluation_case=evaluation_case,
            candidates=candidates,
        )

        # Reuse indicators already calculated during candidate comparison.
        comparison_results = {
            item["method"]: item["indicators"]
            for item in candidate_run["comparison"]["candidates"]
        }

        for result in evaluation["results"]:
            result["candidate_indicators"] = comparison_results.get(
                result["method"],
                result["candidate_indicators"],
            )

        case_results.append(evaluation)
        pipeline_result = select_best_answer(
            query=evaluation_case.question,
            candidates=candidates,
            consistency=candidate_run["comparison"].get("cross_method_consistency"),
        )

        pipeline_decision = evaluate_selection_decision(
            evaluation_case=evaluation_case,
            selected_answer=pipeline_result["selected_answer"],
            abstained=pipeline_result["abstained"],
        )

        evaluation["pipeline_decision"] = pipeline_decision
        evaluation["pipeline_selected_method"] = pipeline_result["selected_method"]
        evaluation["pipeline_abstained"] = pipeline_result["abstained"]
        pipeline_decisions.append(pipeline_decision)

        # Collect results separately for each method.
        for result in evaluation["results"]:
            method = result["method"]
            decision = result["decision_evaluation"]
            indicators = result["candidate_indicators"]

            method_decisions[method].append(decision)

            answer_metrics = (
                decision.get("answer_metrics") or {}
            )

            for metric_name, value in answer_metrics.items():
                method_metrics[method][metric_name].append(
                    value
                )

            for metric_name, value in indicators.items():
                if metric_name == "is_abstained":
                    continue

                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    method_metrics[method][metric_name].append(
                        value
                    )

    # Aggregate performance for each retrieval method.
    method_summaries = {}

    for method, decisions in method_decisions.items():

        decision_performance = (
            calculate_selection_performance(decisions)
        )

        metric_averages = {
            metric_name: _average(values)
            for metric_name, values
            in method_metrics[method].items()
        }

        method_summaries[method] = {
            "decision_performance": decision_performance,
            "average_metrics": metric_averages,
        }

    return {
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "total_evaluation_cases": len(case_results),
        "methods": method_summaries,
        "case_results": case_results,
        "pipeline_performance": calculate_selection_performance(pipeline_decisions)
    }
