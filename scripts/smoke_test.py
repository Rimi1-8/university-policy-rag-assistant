"""Exercise real PDF extraction, embeddings, Chroma, and the downloaded Qwen."""
from pathlib import Path
import json
import sys
from uuid import uuid4
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from policy_assistant.config import get_settings
from policy_assistant.schemas import Upload
from policy_assistant.service import AssistantService
from tests.pdf_factory import make_pdf, SAMPLE_PAGES

if __name__ == "__main__":
    fixture = ROOT / "tests/fixtures/sample_policy.pdf"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    fixture.write_bytes(make_pdf(SAMPLE_PAGES))
    service = AssistantService(get_settings())
    corpus = service.index([Upload(fixture.name, fixture.read_bytes())], str(uuid4()))
    cases = [
        ("What minimum attendance is required to sit examinations?", "75", 1),
        ("What is the deadline for requesting an examination review?", "10", 2),
        ("What is the university registrar's telephone number?", None, None),
    ]
    results = []
    for question, expected, page in cases:
        print("Question:", question, flush=True)
        result = service.ask(corpus, question)
        record = {"question": question, **result.model_dump()}
        results.append(record)
        print(result.status, result.answer, result.elapsed_seconds, "seconds", flush=True)
        if expected is None:
            assert result.status == "insufficient_evidence", record
        else:
            assert result.status == "answered" and expected in result.answer, record
            assert any(page in source.pages for source in result.sources), record
    target = ROOT / "runtime/verification"
    target.mkdir(parents=True, exist_ok=True)
    (target / "smoke.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Real-model smoke checks passed.", flush=True)
