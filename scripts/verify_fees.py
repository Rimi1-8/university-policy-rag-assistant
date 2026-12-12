"""End-to-end verification of complete semester fees on an uploaded PDF."""
from pathlib import Path
import argparse
import json
import sys
from uuid import uuid4
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from policy_assistant.config import get_settings
from policy_assistant.service import AssistantService
from policy_assistant.schemas import Upload
from policy_assistant.embeddings import load_embeddings
from policy_assistant.vector_store import open_store

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    options = parser.parse_args()
    settings = get_settings()
    service = AssistantService(settings)
    def progress(filename, page, total, method):
        print(json.dumps({"file": filename, "page": page, "total": total, "method": method}), flush=True)
    corpus = service.index([Upload(options.pdf.name, options.pdf.read_bytes())], str(uuid4()), on_progress=progress)
    table_data = open_store(corpus.index_path, load_embeddings(str(settings.embedding_path))).get(
        where={"document_type": "fee_schedule"}, include=["metadatas"])
    print("Verified semester schedules:", len(table_data["metadatas"]), flush=True)
    records = []
    first = service.ask(corpus, "complete3rd semester fees")
    assert first.status == "needs_clarification"
    result = service.ask(corpus, "mtech, hosteller and i belong to st category", query_context=first.query_context)
    if result.status == "needs_clarification":
        records.append({"question": "MTech/ST/hosteller", **result.model_dump()})
        result = service.ask(corpus, "regular programme", query_context=result.query_context)
    assert result.status == "answered", result
    assert "32,450" in result.answer and "34,220" in result.answer, result
    assert "23,190" in result.answer and "₹0" in result.answer
    assert result.sources[0].pages == [3]
    records.append({"question": "MTech semester 3 / ST / hosteller", **result.model_dump()})
    for question, required, forbidden in [
        ("Complete regular MTech semester 3 ST hosteller shared room fees", "32,450", "34,220"),
        ("Complete regular MTech semester 3 ST hosteller single room fees", "34,220", "32,450"),
        ("Complete regular MTech semester 3 general hosteller shared room fees", "67,450", "32,450"),
        ("Complete regular MTech semester 3 ST day scholar fees", "23,190", "| Hostel rent"),
    ]:
        answer = service.ask(corpus, question)
        assert answer.status == "answered" and required in answer.answer and forbidden not in answer.answer, answer
        records.append({"question": question, **answer.model_dump()})
    excluded = service.ask(corpus, "Complete regular MTech semester 3 ST hosteller QIP fees")
    assert excluded.status == "insufficient_evidence" and "32,450" not in excluded.answer
    records.append({"question": "QIP exclusion", **excluded.model_dump()})
    target = ROOT / "runtime/verification/fees"
    target.mkdir(parents=True, exist_ok=True)
    (target / "corpus.json").write_text(json.dumps({
        "index_path": str(corpus.index_path), "corpus_id": corpus.corpus_id,
        "files": corpus.files, "pages": corpus.pages, "chunks": corpus.chunks,
    }, indent=2), encoding="utf-8")
    (target / "end_to_end.json").write_text(json.dumps({
        "passed": True, "schedules": len(table_data["metadatas"]), "results": records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Complete-fee scope, exemption, arithmetic, source pages, and follow-up checks passed.", flush=True)
