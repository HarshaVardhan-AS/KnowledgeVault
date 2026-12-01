import time
import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient, models

from embeddings import embed_text, sparse_embed_text
from reranker import rerank_chunks


load_dotenv()

client = QdrantClient(
    url=os.getenv("QDRANT_URL"),
    api_key=os.getenv("QDRANT_API_KEY")
)

USER_ID = 1

QUERY = "What are the different network topologies?"


# --------------------------------------------------
# Retrieve candidate pool
# --------------------------------------------------

dense_query = embed_text(QUERY)

sparse_query = sparse_embed_text([QUERY])[0]

sparse_vector = models.SparseVector(
    indices=sparse_query.indices.tolist(),
    values=sparse_query.values.tolist()
)

results = client.query_points(
    collection_name="knowledgevault",
    prefetch=[
        models.Prefetch(
            query=dense_query,
            using="dense",
            limit=20,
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
            limit=20,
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
    limit=20,
)

chunks = [
    point.payload["text"]
    for point in results.points
]

print(f"Retrieved candidate pool: {len(chunks)} chunks")


# --------------------------------------------------
# Warm-up
# --------------------------------------------------

print("\nWarming up FlashRank...")

rerank_chunks(
    QUERY,
    chunks
)

print("Warm-up complete.")


# --------------------------------------------------
# Benchmark different candidate counts
# --------------------------------------------------

candidate_counts = [5, 10, 13, 15, 20]

print("\n--- FlashRank Benchmark ---")

for count in candidate_counts:

    if count > len(chunks):
        continue

    candidates = chunks[:count]

    start = time.perf_counter()

    reranked = rerank_chunks(
        QUERY,
        candidates
    )

    elapsed = time.perf_counter() - start

    print(
        f"Candidates: {count:2d} | "
        f"Latency: {elapsed * 1000:.2f} ms | "
        f"Returned: {len(reranked)}"
    )