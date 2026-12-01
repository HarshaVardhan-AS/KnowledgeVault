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
DOCUMENT_ID = 3


# ============================================================
# Evaluation set
# ============================================================

queries = [
    {
        "query": "What is a NIC?",
        "relevant": [(DOCUMENT_ID, 0)],
    },
    {
        "query": "What does a switch do?",
        "relevant": [(DOCUMENT_ID, 0)],
    },
    {
        "query": "What are the uses of computer networks?",
        "relevant": [(DOCUMENT_ID, 0), (DOCUMENT_ID, 1)],
    },
    {
        "query": "What is a router?",
        "relevant": [(DOCUMENT_ID, 2), (DOCUMENT_ID, 3)],
    },
    {
        "query": "What is a bridge?",
        "relevant": [(DOCUMENT_ID, 3)],
    },
    {
        "query": "What are the different types of networks?",
        "relevant": [(DOCUMENT_ID, 5)],
    },
    {
        "query": "What is a LAN?",
        "relevant": [(DOCUMENT_ID, 5)],
    },
    {
        "query": "What is a star topology?",
        "relevant": [(DOCUMENT_ID, 6)],
    },
    {
        "query": "What is a mesh topology?",
        "relevant": [(DOCUMENT_ID, 7)],
    },
    {
        "query": "What is a tree topology?",
        "relevant": [(DOCUMENT_ID, 7)],
    },
]


def retrieve_candidates(query: str):

    # --------------------------------------------------------
    # Dense embedding
    # --------------------------------------------------------

    dense_query = embed_text(query)

    # --------------------------------------------------------
    # Sparse embedding
    # --------------------------------------------------------

    sparse_query = sparse_embed_text([query])[0]

    sparse_vector = models.SparseVector(
        indices=sparse_query.indices.tolist(),
        values=sparse_query.values.tolist()
    )

    # --------------------------------------------------------
    # Hybrid retrieval + RRF
    # --------------------------------------------------------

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
                            match=models.MatchValue(
                                value=USER_ID
                            ),
                        ),
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(
                                value=DOCUMENT_ID
                            ),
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
                            match=models.MatchValue(
                                value=USER_ID
                            ),
                        ),
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(
                                value=DOCUMENT_ID
                            ),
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

    return results.points


def point_id(point):
    return (
        point.payload["document_id"],
        point.payload["chunk_index"]
    )


def evaluate_query(item):

    query = item["query"]
    relevant = set(item["relevant"])

    print("\n" + "=" * 70)
    print(f"Query: {query}")
    print("=" * 70)

    points = retrieve_candidates(query)

    # ========================================================
    # RRF ranking
    # ========================================================

    rrf_top5 = points[:5]

    rrf_ids = [
        point_id(point)
        for point in rrf_top5
    ]

    # ========================================================
    # FlashRank reranking
    # ========================================================

    chunks = [
        point.payload["text"]
        for point in points
    ]

    for idx, c in enumerate(chunks):
        print(f"[{idx}] len={len(c)} repr={repr(c[:100])}")
    reranked_text = rerank_chunks(
        query,
        chunks
    )
    print("Reranking worked!")
    # Map chunk text back to its document/chunk identifier.
    text_to_id = {
        point.payload["text"]: point_id(point)
        for point in points
    }

    flashrank_top5_text = reranked_text[:5]

    flashrank_ids = [
        text_to_id[text]
        for text in flashrank_top5_text
    ]

    # ========================================================
    # Recall@5
    # ========================================================

    rrf_hits = relevant.intersection(rrf_ids)
    flashrank_hits = relevant.intersection(flashrank_ids)

    rrf_hit = len(rrf_hits) > 0
    flashrank_hit = len(flashrank_hits) > 0

    print(f"\nRelevant:        {sorted(relevant)}")
    print(f"RRF top-5:       {rrf_ids}")
    print(f"FlashRank top-5: {flashrank_ids}")

    print(
        f"\nRRF Recall@5:       "
        f"{'HIT' if rrf_hit else 'MISS'}"
    )

    print(
        f"FlashRank Recall@5: "
        f"{'HIT' if flashrank_hit else 'MISS'}"
    )

    return rrf_hit, flashrank_hit


# ============================================================
# Run benchmark
# ============================================================

rrf_hits = 0
flashrank_hits = 0

for item in queries:

    rrf_hit, flashrank_hit = evaluate_query(item)

    if rrf_hit:
        rrf_hits += 1

    if flashrank_hit:
        flashrank_hits += 1


# ============================================================
# Summary
# ============================================================

total = len(queries)

print("\n" + "=" * 70)
print("RETRIEVAL QUALITY SUMMARY")
print("=" * 70)

print(f"Queries evaluated: {total}")

print(
    f"RRF Recall@5:       "
    f"{rrf_hits}/{total} "
    f"({rrf_hits / total:.1%})"
)

print(
    f"FlashRank Recall@5: "
    f"{flashrank_hits}/{total} "
    f"({flashrank_hits / total:.1%})"
)