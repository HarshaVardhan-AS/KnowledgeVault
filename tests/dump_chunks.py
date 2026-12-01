import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient, models

load_dotenv()

client = QdrantClient(
    url=os.getenv("QDRANT_URL"),
    api_key=os.getenv("QDRANT_API_KEY")
)

USER_ID = 1


results = client.scroll(
    collection_name="knowledgevault",
    scroll_filter=models.Filter(
        must=[
            models.FieldCondition(
                key="user_id",
                match=models.MatchValue(value=USER_ID),
            ),
        ]
    ),
    limit=100,
    with_payload=True,
    with_vectors=False,
)


points, _ = results

points.sort(
    key=lambda point: point.payload["chunk_index"]
)

print(f"Found {len(points)} chunks\n")

for point in points:
    payload = point.payload

    print("=" * 80)
    print(f"Chunk index: {payload['chunk_index']}")
    print("-" * 80)
    print(payload["text"])
    print()