import time
import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient, models

from embeddings import embed_text, sparse_embed_text
from reranker import rerank_chunks
from llm_service import generate_answer


load_dotenv()

client = QdrantClient(
    url=os.getenv("QDRANT_URL"),
    api_key=os.getenv("QDRANT_API_KEY")
)

USER_ID = 1


def benchmark_query(query: str):
    print(f"\n{'=' * 60}")
    print(f"Query: {query}")
    print(f"{'=' * 60}")

    # --------------------------------------------------
    # 1. Dense query embedding
    # --------------------------------------------------
    start = time.perf_counter()

    dense_query = embed_text(query)

    dense_time = time.perf_counter() - start

    # --------------------------------------------------
    # 2. Sparse query embedding
    # --------------------------------------------------
    start = time.perf_counter()

    sparse_query = sparse_embed_text([query])[0]

    sparse_time = time.perf_counter() - start

    sparse_vector = models.SparseVector(
        indices=sparse_query.indices.tolist(),
        values=sparse_query.values.tolist()
    )

    # --------------------------------------------------
    # 3. Dense + sparse retrieval + RRF
    # --------------------------------------------------
    start = time.perf_counter()

    results = client.query_points(
        collection_name="knowledgevault",
        prefetch=[
            models.Prefetch(
                query=dense_query,
                using="dense",
                limit=15,
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="user_id",
                            match=models.MatchValue(value=USER_ID),
                        ),
                    ],
                ),
            ),
            models.Prefetch(
                query=sparse_vector,
                using="sparse",
                limit=15,
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="user_id",
                            match=models.MatchValue(value=USER_ID),
                        ),
                    ],
                ),
            ),
        ],
        query=models.FusionQuery(
            fusion=models.Fusion.RRF
        ),
        limit=15,
    )

    retrieval_time = time.perf_counter() - start

    chunks = [
        point.payload["text"]
        for point in results.points
    ]

    # --------------------------------------------------
    # 4. FlashRank reranking
    # --------------------------------------------------
    start = time.perf_counter()

    reranked = rerank_chunks(query, chunks)

    rerank_time = time.perf_counter() - start

    final_chunks = reranked[:5]

    # --------------------------------------------------
    # 5. Gemini generation
    # --------------------------------------------------
    start = time.perf_counter()

    first_chunk_time = None
    response_text = ""

    for chunk in generate_answer(query, final_chunks):

        if first_chunk_time is None:
            first_chunk_time = time.perf_counter() - start

        response_text += chunk

    generation_time = time.perf_counter() - start

    # --------------------------------------------------
    # 6. End-to-end latency
    # --------------------------------------------------
    total_time = (
        dense_time
        + sparse_time
        + retrieval_time
        + rerank_time
        + generation_time
    )

    print(f"\nDense embedding: {dense_time * 1000:.2f} ms")
    print(f"Sparse embedding: {sparse_time * 1000:.2f} ms")
    print(f"Qdrant + RRF:    {retrieval_time * 1000:.2f} ms")
    print(f"FlashRank:       {rerank_time * 1000:.2f} ms")
    print(f"TTFT:            {first_chunk_time * 1000:.2f} ms")
    print(f"Generation:      {generation_time * 1000:.2f} ms")
    print(f"Total E2E:       {total_time * 1000:.2f} ms")

    print(f"Retrieved:       {len(chunks)} chunks")
    print(f"Answer chars:    {len(response_text)}")

    return {
        "dense": dense_time,
        "sparse": sparse_time,
        "retrieval": retrieval_time,
        "rerank": rerank_time,
        "ttft": first_chunk_time,
        "generation": generation_time,
        "total": total_time,
    }


queries = [
    "What is a NIC?",
    "What are the different network topologies?",
    "Compare a router and a bridge.",
]

for query in queries:
    benchmark_query(query)