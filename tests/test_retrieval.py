from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from policy_assistant.config import Settings
from policy_assistant.retrieval import retrieve
from policy_assistant.vector_store import open_store

class TestEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [[1.0, 0.0, 0.1] for text in texts]
    def embed_query(self, text):
        return [1.0, 0.0, 0.1]

def test_actual_chroma_filter_includes_shared_policies_and_excludes_wrong_scope(tmp_path):
    store = open_store(tmp_path, TestEmbeddings())
    scopes = [("cse", "CSE", "2026-27"), ("old", "CSE", "2025-26"),
              ("mech", "MECH", "2026-27"), ("shared", "ALL", "ALL")]
    documents = [Document(page_content="Attendance policy", metadata={
        "chunk_id": name, "programme": programme, "academic_year": year,
    }) for name, programme, year in scopes]
    store.add_documents(documents, ids=[name for name, _, _ in scopes])
    found = retrieve(store, "attendance", Settings(), "CSE", "2026-27")
    assert {d.metadata["chunk_id"] for d in found} == {"cse", "shared"}
