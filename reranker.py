from flashrank import Ranker, RerankRequest
ranker = Ranker(model_name="ms-marco-MiniLM-L-12-v2")



def rerank_chunks(query:str, chunks : list[str]):
    passages = [{"text": chunk} for chunk in chunks]
    rerank_request = RerankRequest(
        query=query,
        passages=passages,

    )
    results = ranker.rerank(rerank_request)
    final_results = []
    for result in results:
        if result['score'] > 0.01:
            final_results.append(result["text"])
    return final_results
# chunks = [
#     "Paris is the capital of France.",
#     "AI is the simulation of human intelligence.",
#     "AI systems can reason and learn.",
#     "Joe Mama is Gae."
# ]
#
# rerank_chunks("what is Artificial intelligence?", chunks)