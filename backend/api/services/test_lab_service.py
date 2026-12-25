
import time
import math
from api.services.retrieval_pipeline_service import retrieve
from api.services.generation_service import generate_answer
from api.services.answer_metrics_service import (
    calculate_exact_match,
    calculate_token_f1,
    calculate_answer_relevance,
    calculate_answer_correctness,
    calculate_context_support,
)
from api.services.answer_reliability_service import (
    is_abstained,
    evaluate_selection_decision,
)


TEST_METHODS = [
    {
        "name": "Semantic",
        "strategy": "semantic",
        "rerank": False,
        "lexical_engine": "bm25",
    },
    {
        "name": "BM25",
        "strategy": "lexical",
        "rerank": False,
        "lexical_engine": "bm25",
    },
    {
        "name": "PostgreSQL FTS",
        "strategy": "lexical",
        "rerank": False,
        "lexical_engine": "postgres_fts",
    },
    {
        "name": "Hybrid + Reranking",
        "strategy": "hybrid",
        "rerank": True,
        "lexical_engine": "bm25",
    },
]


def calculate_test_retrieval_metrics(
    evaluation_case,
    passages,
    k,
):
    relevant_ids = set(
        evaluation_case.relevant_passages.values_list(
            "chunk_id",
            flat=True,
        )
    )

    if not relevant_ids:
        return {
            "recall_at_k": None,
            "precision_at_k": None,
            "hit_rate_at_k": None,
            "mrr": None,
            "ndcg_at_k": None,
        }

    retrieved_ids = [
        item["chunk"].id
        for item in passages
    ]

    top_k_ids = retrieved_ids[:k]

    relevant_retrieved = [
        chunk_id
        for chunk_id in top_k_ids
        if chunk_id in relevant_ids
    ]

    recall = len(relevant_retrieved) / len(relevant_ids)

    precision = (
        len(relevant_retrieved) / len(top_k_ids)
        if top_k_ids else None
    )

    hit_rate = 1.0 if relevant_retrieved else 0.0

    mrr = 0.0

    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_ids:
            mrr = 1.0 / rank
            break

    dcg = 0.0

    for rank, chunk_id in enumerate(top_k_ids, start=1):
        if chunk_id in relevant_ids:
            dcg += 1.0 / math.log2(rank + 1)

    ideal_count = min(len(relevant_ids), k)

    idcg = sum(
        1.0 / math.log2(rank + 1)
        for rank in range(1, ideal_count + 1)
    )

    ndcg = dcg / idcg if idcg else 0.0

    return {
        "recall_at_k": round(recall, 4),
        "precision_at_k": (
            round(precision, 4)
            if precision is not None else None
        ),
        "hit_rate_at_k": hit_rate,
        "mrr": round(mrr, 4),
        "ndcg_at_k": round(ndcg, 4),
    }


def run_single_test(
    question,
    expected_answer="",
    top_k=5,
    evaluation_case=None,
):
    results = []

    for method in TEST_METHODS:
        retrieval_start = time.perf_counter()

        passages = retrieve(
            query=question,
            strategy=method["strategy"],
            top_k=top_k,
            rerank=method["rerank"],
            lexical_engine=method["lexical_engine"],
        )

        retrieval_latency = (
            time.perf_counter() - retrieval_start
        ) * 1000

        generation_start = time.perf_counter()

        answer = generate_answer(
            question,
            passages,
        )

        generation_latency = (
            time.perf_counter() - generation_start
        ) * 1000

        context = "\n".join(
            item["chunk"].text
            for item in passages
        )

        metrics = {
            "answer_relevance": calculate_answer_relevance(
                question,
                answer,
            ),
            "context_support": calculate_context_support(
                answer,
                context,
            ),
        }
        if evaluation_case:
            metrics["retrieval"] = calculate_test_retrieval_metrics(
                evaluation_case,
                passages,
                top_k,
            )
        else:
            metrics["retrieval"] = None

        if expected_answer:
            metrics.update({
                "exact_match": calculate_exact_match(
                    expected_answer,
                    answer,
                ),
                "token_f1": calculate_token_f1(
                    expected_answer,
                    answer,
                ),
                "answer_correctness": calculate_answer_correctness(
                    expected_answer,
                    answer,
                ),
            })
        else:
            metrics.update({
                "exact_match": None,
                "token_f1": None,
                "answer_correctness": None,
            })

        retrieved_passages = []

        for rank, item in enumerate(passages, start=1):
            chunk = item["chunk"]
            document = chunk.document_version.document

            retrieved_passages.append({
                "rank": rank,
                "score": round(float(item["score"]), 4),
                "chunk_id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "document": document.source_name,
                "text": chunk.text,
            })

        decision_evaluation = None

        if evaluation_case:
            decision_evaluation = evaluate_selection_decision(
                evaluation_case=evaluation_case,
                selected_answer=answer,
                abstained=is_abstained(answer),
            )

        results.append({
            "method": method["name"],
            "answer": answer,
            "retrieval_latency_ms": round(
                retrieval_latency, 2
            ),
            "generation_latency_ms": round(
                generation_latency, 2
            ),
            "retrieved_count": len(passages),
            "metrics": metrics,
            "decision_evaluation": decision_evaluation,
            "passages": retrieved_passages,
        })

    return {
        "question": question,
        "top_k": top_k,
        "results": results,
    }