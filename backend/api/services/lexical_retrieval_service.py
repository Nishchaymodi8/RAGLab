
from rank_bm25 import BM25Okapi

from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db.models import F

from rag.models import Chunk


def tokenize(text):
    return text.lower().split()


def load_chunk_results(ranked_results):
    """
    Convert ranked (chunk_id, score) pairs into the
    standardized retrieval result structure.
    """

    if not ranked_results:
        return []

    chunk_ids = [
        chunk_id
        for chunk_id, score in ranked_results
    ]

    chunks = (
        Chunk.objects
        .filter(id__in=chunk_ids)
        .select_related("document_version__document")
    )

    chunk_lookup = {
        chunk.id: chunk
        for chunk in chunks
    }

    return [
        {
            "chunk": chunk_lookup[chunk_id],
            "score": float(score),
        }
        for chunk_id, score in ranked_results
        if chunk_id in chunk_lookup
    ]


def retrieve_chunks_lexical_bm25(query, top_k=5):
    """
    BM25 lexical retrieval.

    Fetches only IDs and text initially to reduce ORM
    memory overhead.
    """

    if not query.strip() or top_k <= 0:
        return []

    chunk_data = list(
        Chunk.objects
        .exclude(text="")
        .values_list("id", "text")
    )

    if not chunk_data:
        return []

    chunk_ids = [item[0] for item in chunk_data]

    corpus = [
        tokenize(item[1])
        for item in chunk_data
    ]

    bm25 = BM25Okapi(corpus)

    query_tokens = tokenize(query)
    scores = bm25.get_scores(query_tokens)

    ranked_results = [
        (chunk_id, float(score))
        for chunk_id, score in zip(chunk_ids, scores)
        if score > 0
    ]

    ranked_results.sort(
        key=lambda item: item[1],
        reverse=True,
    )

    return load_chunk_results(ranked_results[:top_k])



def retrieve_chunks_lexical_postgres_fts(query, top_k=5):
    """
    PostgreSQL Full-Text Search using OR-based term matching
    and SearchRank with the simple configuration.
    """

    if not query.strip() or top_k <= 0:
        return []

    query_tokens = tokenize(query)

    if not query_tokens:
        return []

    search_queries = [
        SearchQuery(
            token,
            config="simple",
        )
        for token in query_tokens
    ]

    search_query = search_queries[0]

    for term in search_queries[1:]:
        search_query |= term

    ranked_results = list(
        Chunk.objects
        .filter(search_vector=search_query)
        .annotate(
            rank=SearchRank(
                F("search_vector"),
                search_query,
            )
        )
        .order_by("-rank", "id")
        .values_list("id", "rank")[:top_k]
    )

    ranked_results = [
        (chunk_id, float(score))
        for chunk_id, score in ranked_results
    ]

    return load_chunk_results(ranked_results)


def retrieve_chunks_lexical(
    query,
    top_k=5,
    engine="bm25",
):
    """
    Common lexical retrieval interface.

    Supported engines:
        - bm25
        - postgres_fts
    """

    if engine == "bm25":
        return retrieve_chunks_lexical_bm25(
            query,
            top_k=top_k,
        )

    elif engine == "postgres_fts":
        return retrieve_chunks_lexical_postgres_fts(
            query,
            top_k=top_k,
        )

    else:
        raise ValueError(
            f"Unknown lexical retrieval engine: {engine}"
        )
