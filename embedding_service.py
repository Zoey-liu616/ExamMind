from accounts_bc import data_dir
import numpy as np
from threading import Lock

_index_lock = Lock()
import json
from pathlib import Path

from functools import lru_cache


@lru_cache(maxsize=1)
def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )

class MaterialError(ValueError):
    """Safe, user-facing instructions for recovering a missing index."""


def prepare_text(file_path):
    from document_processor import extract_pdf, create_chunks, save_chunks
    folder = data_dir() / "processed" / Path(file_path).stem
    path = folder / "chunks.json"
    try:
        chunks = json.loads(path.read_text(encoding="utf8"))
        if isinstance(chunks, list) and chunks and all(
            isinstance(c, dict) and c.get("source") == Path(file_path).name
            and isinstance(c.get("content"), str) and c["content"].strip()
            and "page" in c for c in chunks
        ):
            return chunks
    except (OSError, ValueError):
        pass
    try:
        chunks = create_chunks(extract_pdf(file_path))
        if chunks:
            (folder / "embeddings.npy").unlink(missing_ok=True)
            save_chunks(file_path, chunks)
            return chunks
    except Exception as exc:
        raise MaterialError("无法读取课件，请确认原文件仍在资料管理中。") from exc
    raise MaterialError("没有找到可读取的文字。可先阅读原页，扫描件请做 OCR 后再上传。")


def _valid(matrix, count, width=None):
    return (isinstance(matrix, np.ndarray) and matrix.ndim == 2
            and matrix.shape[0] == count and matrix.shape[1] > 0
            and (width is None or matrix.shape[1] == width)
            and matrix.dtype.kind == "f" and np.isfinite(matrix).all())


def _index(file_path, chunks, width=None, force=False):
    from uuid import uuid4
    path = data_dir() / "processed" / Path(file_path).stem / "embeddings.npy"
    with _index_lock:
        if not force and path.is_file():
            try:
                matrix = np.load(path, allow_pickle=False)
                if _valid(matrix, len(chunks), width):
                    return matrix
            except (OSError, ValueError, EOFError):
                pass
        temp = path.with_suffix("." + uuid4().hex + ".tmp")
        try:
            matrix = load_model().encode([c["content"] for c in chunks], show_progress_bar=False)
            if not _valid(matrix, len(chunks), width):
                raise ValueError("invalid embeddings")
            with temp.open("xb") as output:
                np.save(output, matrix, allow_pickle=False)
            temp.replace(path)
            return matrix
        except Exception as exc:
            raise MaterialError("暂时无法准备课件检索。请稍后重试，或先阅读课件原页。") from exc
        finally:
            temp.unlink(missing_ok=True)


def generate_embeddings(file_path):
    return _index(file_path, prepare_text(file_path), force=True)


def search_chunks(file_path, query, top_k=3):
    all_chunks = prepare_text(file_path)
    try:
        query_embedding = load_model().encode(query)
    except Exception as exc:
        raise MaterialError("检索模型暂时不可用。首次加载需要下载模型，请稍后重试。") from exc
    embeddings = _index(file_path, all_chunks, len(query_embedding))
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

