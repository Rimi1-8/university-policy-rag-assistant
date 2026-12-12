import json
import pytest
from policy_assistant.config import Settings
from policy_assistant.embeddings import embedding_tokenizer
from policy_assistant.ingestion import extract_chunks, safe_filename
from policy_assistant.schemas import AssistantError, Upload
from tests.pdf_factory import make_pdf, SAMPLE_PAGES

def test_pdf_sections_and_page_provenance():
    settings = Settings()
    tokenizer = embedding_tokenizer(str(settings.embedding_path))
    documents, pages = extract_chunks(Upload("policy.pdf", make_pdf(SAMPLE_PAGES)), tokenizer, settings)
    assert pages == 3
    attendance = next(d for d in documents if "75%" in d.page_content)
    review = next(d for d in documents if "10 working days" in d.page_content)
    assert json.loads(attendance.metadata["pages"]) == [1]
    assert json.loads(review.metadata["pages"]) == [2]
    assert "Attendance" in attendance.metadata["section"]
    assert all(len(tokenizer.encode(d.page_content)) <= 256 for d in documents)

def test_scope_metadata_and_safe_upload_name():
    settings = Settings()
    tokenizer = embedding_tokenizer(str(settings.embedding_path))
    documents, _ = extract_chunks(
        Upload("../../policy.pdf", make_pdf(SAMPLE_PAGES)), tokenizer, settings,
        {"programme": "BTECH_CSE", "academic_year": "2026-27"},
    )
    assert documents[0].metadata["programme"] == "BTECH_CSE"
    assert documents[0].metadata["academic_year"] == "2026-27"
    assert safe_filename("../../policy.pdf") == "policy.pdf"

def test_reject_invalid_or_unreadable_pdf():
    settings = Settings()
    tokenizer = embedding_tokenizer(str(settings.embedding_path))
    with pytest.raises(AssistantError, match="valid PDF"):
        extract_chunks(Upload("bad.pdf", b"not a pdf"), tokenizer, settings)
    with pytest.raises(AssistantError, match="no readable text"):
        extract_chunks(Upload("scan.pdf", make_pdf([[]])), tokenizer, settings)

def test_sections_can_continue_across_pages():
    settings = Settings()
    tokenizer = embedding_tokenizer(str(settings.embedding_path))
    documents, _ = extract_chunks(Upload("policy.pdf", make_pdf([
        ["1. Attendance Requirements", "Students need 75% attendance."],
        ["An exception requires documented medical approval."],
    ])), tokenizer, settings)
    matching = next(d for d in documents if "medical approval" in d.page_content)
    assert 2 in json.loads(matching.metadata["pages"])
    assert "Attendance" in matching.metadata["section"]
