from app.services.ingestion import load_file, chunk_documents
from pathlib import Path


docs = load_file(Path("data/sample_kb/company_hr_handbook.md"))

chunked_docs = chunk_documents(docs)
print(chunked_docs)
print(f"Loaded {len(docs)} documents and chunked into {len(chunked_docs)} chunks.")