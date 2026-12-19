from accounts_bc import data_dir
import numpy as np
import json
from pathlib import Path

from functools import lru_cache


@lru_cache(maxsize=1)
def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )

def generate_embeddings(file_path):
    folder = (data_dir() / "processed") / Path(file_path).stem

    with open(folder / "chunks.json", "r", encoding="utf-8") as file:
        all_chunks = json.load(file)

    if not all_chunks:
        raise ValueError("没有可向量化的文本块")

    texts = [chunk["content"] for chunk in all_chunks]

    model = load_model()

    embeddings = model.encode(
        texts,
        show_progress_bar=True
    )

    np.save(folder / "embeddings.npy", embeddings)

    return embeddings

def search_chunks(file_path, query, top_k=3):
    folder = (data_dir() / "processed") / Path(file_path).stem

    with open(folder / "chunks.json", "r", encoding="utf-8") as file:
        all_chunks = json.load(file)

    embeddings = np.load(folder / "embeddings.npy")

    model = load_model()
    query_embedding = model.encode(query)

    results = []

    for i, embedding in enumerate(embeddings):
        score = cosine_similarity(query_embedding, embedding)

        results.append({
            "source": all_chunks[i]["source"],
            "page": all_chunks[i]["page"],
            "content": all_chunks[i]["content"],
            "score": float(score)
        })

    results.sort(key=lambda x: x["score"], reverse=True)

    return results[:top_k]

def cosine_similarity(A, B):
    dot_product = np.dot(A, B)
    norm_A = np.linalg.norm(A)
    norm_B = np.linalg.norm(B)

    if norm_A == 0 or norm_B == 0:
        return 0.0

    return dot_product / (norm_A * norm_B)

