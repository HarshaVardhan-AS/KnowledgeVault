from reranker import ranker

print("Model inputs:")
for inp in ranker.session.get_inputs():
    print(
        f"name={inp.name}, "
        f"shape={inp.shape}, "
        f"type={inp.type}"
    )