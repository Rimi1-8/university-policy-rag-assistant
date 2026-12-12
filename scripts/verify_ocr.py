"""Verify OCR ingestion and a real Qwen answer on a supplied scanned PDF."""
from pathlib import Path
import argparse
import json
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from policy_assistant.config import get_settings
from policy_assistant.embeddings import load_embeddings
from policy_assistant.schemas import Upload
from policy_assistant.service import AssistantService
from policy_assistant.vector_store import open_store

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--question", default="Which academic year does this fee structure apply to?")
    parser.add_argument("--expected", default="2026-27")
    options = parser.parse_args()
    settings = get_settings()
    service = AssistantService(settings)
    start = perf_counter()
    def progress(filename, page, total, method):
        print(json.dumps({"file": filename, "page": page, "total": total, "method": method}), flush=True)
    corpus = service.index([Upload(options.pdf.name, options.pdf.read_bytes())], str(uuid4()), on_progress=progress)
    records = open_store(corpus.index_path, load_embeddings(str(settings.embedding_path))).get(
        include=["documents", "metadatas"]
    )
    ocr_pages = sorted({page for metadata in records["metadatas"]
                        for page in json.loads(metadata["ocr_pages"])})
    assert ocr_pages, "No scanned pages were processed"
    print("OCR complete:", corpus.pages, "pages;", corpus.chunks, "passages;", round(perf_counter() - start, 2), "seconds", flush=True)
    answer = service.ask(corpus, options.question)
    assert answer.status == "answered", answer
    assert options.expected in answer.answer, answer
    assert answer.sources and all(1 <= page <= corpus.pages for source in answer.sources for page in source.pages)
    target = ROOT / "runtime/verification/ocr"
    target.mkdir(parents=True, exist_ok=True)
    (target / "passages.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    report = {
        "file": options.pdf.name, "pages": corpus.pages, "ocr_pages": ocr_pages,
        "passages": corpus.chunks, "question": options.question,
        "answer": answer.model_dump(), "passed": True,
    }
    (target / "verification.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True), flush=True)
