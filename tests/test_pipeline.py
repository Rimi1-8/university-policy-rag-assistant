import json
from types import SimpleNamespace
import pytest
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda
from policy_assistant.config import Settings
from policy_assistant.embeddings import generation_tokenizer
from policy_assistant.pipeline import PolicyPipeline
from policy_assistant.schemas import AssistantError

def passage():
    return Document(page_content="Students need 75% attendance.", metadata={
        "chunk_id": "attendance-1", "filename": "policy.pdf", "section": "Attendance",
        "page_start": 2, "page_end": 2, "pages": "[2]", "page_labels": '["1"]',
    })

class Store:
    def __init__(self, documents):
        self.documents = documents
        self.kwargs = None
    def similarity_search_with_score(self, question, **kwargs):
        self.kwargs = kwargs
        return [(d, 0.1) for d in self.documents]

def pipeline(documents, payload, **overrides):
    settings = Settings(**overrides)
    tokenizer = generation_tokenizer(str(settings.tokenizer_path))
    return PolicyPipeline(Store(documents), RunnableLambda(lambda _: json.dumps(payload)), tokenizer, settings)

def test_grounded_result_preserves_source_page():
    result = pipeline([passage()], {
        "status": "answered", "answer": "You need 75% attendance [S1].", "citations": ["S1"]
    }).invoke("What attendance is required?")
    assert result.sources[0].pages == [2]
    assert result.retrieved_ids == ["attendance-1"]
    assert result.sources[0].page_labels == ["1"]

def test_no_evidence_does_not_invoke_model():
    settings = Settings()
    def should_not_run(_):
        raise AssertionError("Model should not run without evidence")
    chain = PolicyPipeline(Store([]), RunnableLambda(should_not_run),
                           generation_tokenizer(str(settings.tokenizer_path)), settings)
    assert chain.invoke("What is the registrar's phone number?").status == "insufficient_evidence"

def test_unknown_or_missing_citation_is_rejected():
    for citations, answer in [(["S99"], "75% [S99]."), ([], "75%.")]:
        with pytest.raises(AssistantError, match="verifiable citations"):
            pipeline([passage()], {"status": "answered", "answer": answer, "citations": citations}).invoke("Attendance?")

def test_context_budget_abstains_instead_of_silent_truncation():
    result = pipeline([passage()], {"status": "answered", "answer": "75% [S1]", "citations": ["S1"]},
                      context_tokens=128).invoke("What attendance is required?")
    assert result.status == "insufficient_evidence"

def test_model_can_flag_missing_evidence():
    result = pipeline([passage()], {
        "status": "insufficient_evidence", "answer": "No phone number in the sources.", "citations": []
    }).invoke("What is the registrar's phone number?")
    assert result.status == "insufficient_evidence"
    assert not result.sources

def test_empty_question_is_rejected():
    with pytest.raises(AssistantError, match="Enter a question"):
        pipeline([], {}).invoke(" ")


def test_verified_source_ids_are_rendered_when_model_omits_inline_formatting():
    result = pipeline([passage()], {
        "status": "answered", "answer": "You need 75% attendance.", "citations": ["S1"]
    }).invoke("Attendance?")
    assert result.answer.endswith("[S1]")
    assert result.sources[0].filename == "policy.pdf"

def test_truncated_model_output_is_rejected():
    from langchain_core.messages import AIMessage
    settings = Settings()
    chain = PolicyPipeline(Store([passage()]), RunnableLambda(lambda _: AIMessage(
        content='{"status":"answered","answer":"75% [S1]","citations":["S1"]}',
        response_metadata={"done_reason": "length"},
    )), generation_tokenizer(str(settings.tokenizer_path)), settings)
    with pytest.raises(AssistantError, match="length limit"):
        chain.invoke("Attendance?")
