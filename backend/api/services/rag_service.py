from api.services.retrieval_pipeline_service import retrieve

from api.services.generation_service import generate_answer

from api.services.answer_reliability_service import compare_candidates

def run_rag(query,top_k=5,strategy="semantic",rerank=False,):
    
    retrieved_chunks = retrieve(
        query,
        strategy=strategy,
        top_k=top_k,
        rerank=rerank,
    )

    answer = generate_answer(
        query,
        retrieved_chunks,
    )

    sources = []

    for item in retrieved_chunks:
        chunk = item["chunk"]

        sources.append({
            "chunk_id": chunk.id,
            "document": chunk.document_version.document.source_name,
            "rank": len(sources) + 1,
            "score": item["score"],
            "text": chunk.text,
        })

    return {
        "query": query,
        "answer": answer,
        "sources": sources,
    }

def run_all_candidates(query, top_k=5):
    """
    Run all four retrieval strategies and generate
    one candidate answer from each strategy.
    """

    strategies = [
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

    candidates = []

    for method in strategies:
        retrieved_chunks = retrieve(
            query,
            strategy=method["strategy"],
            top_k=top_k,
            rerank=method["rerank"],
            lexical_engine=method["lexical_engine"],
        )

        answer = generate_answer(
            query,
            retrieved_chunks,
        )

        candidates.append({
            "method": method["name"],
            "answer": answer,
            "retrieved_chunks": retrieved_chunks,
        })

    comparison = compare_candidates(
        query,
        candidates,
    )

    return {
        "candidates": candidates,
        "comparison": comparison,
    }