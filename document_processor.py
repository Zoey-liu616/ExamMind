from accounts_bc import data_dir
import pymupdf
from pathlib import Path
import json

def extract_pdf(file_path):
    documents=[]

    with pymupdf.open(file_path)as doc:
        for i,page in enumerate(doc):
            text = page.get_text().strip()
            text = text.replace("§"," ")

            if not text or text.isdigit():
                continue

            documents.append({
            "source":Path(file_path).name,
            "page":i+1,
            "content":text
                        })
    return documents

def chunk_text(text, chunk_size=350, overlap=50):
    chunks = []
    step = chunk_size - overlap

    for start in range(0, len(text), step):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)

        if end >= len(text):
            break

    return chunks

def create_chunks(documents):
    all_chunks = []

    for document in documents:
        chunks = chunk_text(document["content"])

        for chunk in chunks:
            all_chunks.append({
                "source": document["source"],
                "page": document["page"],
                "content": chunk
            })

    return all_chunks

def save_chunks(file_path, all_chunks):
    folder = (data_dir() / "processed") / Path(file_path).stem
    folder.mkdir(parents=True, exist_ok=True)

    with open(folder / "chunks.json", "w", encoding="utf-8") as file:
        json.dump(all_chunks, file, ensure_ascii=False, indent=4)

