"""Project-local, session-isolated PDF collections."""
from hashlib import sha256
import json
from pathlib import Path
from uuid import UUID
from filelock import FileLock
from .config import Settings
from .embeddings import embedding_tokenizer, load_embeddings
from .ingestion import INGESTION_VERSION, extract_chunks, safe_filename
from .schemas import AssistantError, Corpus, Upload

def open_store(index_path: Path, embeddings):
    from langchain_chroma import Chroma
    return Chroma(
        collection_name="policy_passages", persist_directory=str(index_path / "chroma"),
        embedding_function=embeddings, collection_metadata={"hnsw:space": "cosine"},
    )

def index_uploads(uploads: list[Upload], session_id: str, settings: Settings, on_progress=None) -> Corpus:
    session_id = str(UUID(session_id))
    if not uploads or len(uploads) > settings.max_files:
        raise AssistantError(f"Upload between 1 and {settings.max_files} PDFs.")
    if sum(len(upload.content) for upload in uploads) > settings.max_upload_mb * 1024 * 1024:
        raise AssistantError(f"Keep the total upload below {settings.max_upload_mb} MB.")
    metadata_path = settings.data_path / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    signature = {
        "schema": INGESTION_VERSION, "embedding": "all-MiniLM-L6-v2", "chunk": settings.chunk_tokens,
        "overlap": settings.chunk_overlap, "metadata": metadata,
        "ocr": {"enabled": settings.ocr_enabled, "engine": "rapidocr-onnxruntime-1.4.4",
                "scale": settings.ocr_scale, "max_dimension": settings.ocr_max_dimension,
                "confidence": settings.ocr_min_confidence, "min_native_chars": settings.ocr_min_native_chars},
        "files": sorted((safe_filename(u.filename), sha256(u.content).hexdigest()) for u in uploads),
    }
    corpus_id = sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
    index_path = settings.data_path / "indexes" / session_id / corpus_id
    index_path.mkdir(parents=True, exist_ok=True)
    manifest = index_path / "index.json"
    with FileLock(str(index_path / "index.lock"), timeout=300):
        if manifest.exists():
            saved = json.loads(manifest.read_text(encoding="utf-8"))
            return Corpus(index_path, corpus_id, saved["files"], saved["pages"], saved["chunks"])
        tokenizer = embedding_tokenizer(str(settings.embedding_path))
        documents, pages = [], 0
        upload_path = settings.data_path / "uploads" / session_id / corpus_id
        upload_path.mkdir(parents=True, exist_ok=True)
        for upload in uploads:
            chunks, count = extract_chunks(upload, tokenizer, settings, metadata.get(safe_filename(upload.filename)), on_progress=on_progress)
            documents.extend(chunks)
            pages += count
            digest = sha256(upload.content).hexdigest()
            (upload_path / f"{digest}.pdf").write_bytes(upload.content)
        if len(documents) > 5000:
            raise AssistantError("Too many passages. Use a smaller group of PDFs.")
        store = open_store(index_path, load_embeddings(str(settings.embedding_path)))
        for start in range(0, len(documents), 64):
            batch = documents[start:start + 64]
            store.add_documents(batch, ids=[document.metadata["chunk_id"] for document in batch])
        saved = {"files": len(uploads), "pages": pages, "chunks": len(documents), "signature": signature}
        temporary_manifest = manifest.with_suffix(".tmp")
        temporary_manifest.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        temporary_manifest.replace(manifest)
    return Corpus(index_path, corpus_id, len(uploads), pages, len(documents))
