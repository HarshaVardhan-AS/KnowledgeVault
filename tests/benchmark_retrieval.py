import time
from qdrant_client import QdrantClient, models
import os
from dotenv import load_dotenv

from embeddings import embed_text, sparse_embed_text
from reranker import rerank_chunks

load_dotenv()

client = QdrantClient(
    url=os.getenv("QDRANT_URL"),
    api_key=os.getenv("QDRANT_API_KEY")
)

USER_ID = 1  # <-- change this


def benchmark_query(query: str):
    print(f"\nQuery: {query}")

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

    # --------------------------------------------------
    # Results
    # --------------------------------------------------
    total_time = (
        dense_time
        + sparse_time
        + retrieval_time
        + rerank_time
    )

    print(f"  Dense embedding: {dense_time * 1000:.2f} ms")
    print(f"  Sparse embedding: {sparse_time * 1000:.2f} ms")
    print(f"  Qdrant + RRF:    {retrieval_time * 1000:.2f} ms")
    print(f"  FlashRank:       {rerank_time * 1000:.2f} ms")
    print(f"  Total retrieval: {total_time * 1000:.2f} ms")
    print(f"  Retrieved:       {len(chunks)} chunks")

    return reranked[:5]


queries = [
    "What is the main purpose of this document?",
    "What are the key requirements?",
    "Explain the architecture described in the document.",
    "What problems does this system solve?",
    "What are the important implementation details?",
]

for query in queries:
    benchmark_query(query)