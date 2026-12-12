"""Combine semantic and exact-keyword retrieval, then retain a small evidence set."""
import re
import unicodedata
from langchain_core.documents import Document

def build_filter(programme=None, academic_year=None):
    conditions = []
    if programme:
        conditions.append({"$or": [{"programme": programme}, {"programme": "ALL"}]})
    if academic_year:
        conditions.append({"$or": [{"academic_year": academic_year}, {"academic_year": "ALL"}]})
    if not conditions:
        return None
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}

def lexical_tokens(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"\bm[.\s]*tech\b", "mtech", text)
    text = re.sub(r"\bb[.\s]*tech\b", "btech", text)
    replacements = {"fees": "fee", "tution": "tuition", "sem": "semester",
                    "third": "3", "3rd": "3", "hosteller": "hostel", "charges": "charge"}
    return [replacements.get(token, token) for token in re.findall(r"\w+", text)]

def retrieve(store, question, settings, programme=None, academic_year=None):
    kwargs = {"k": max(20, settings.top_k)}
    scope = build_filter(programme, academic_year)
    if scope:
        kwargs["filter"] = scope
    dense = [document for document, distance in store.similarity_search_with_score(question, **kwargs)
             if 1.0 - distance >= settings.min_similarity]
    try:
        from rank_bm25 import BM25Plus
        data = store.get(where=scope, include=["documents", "metadatas"])
        documents = [Document(page_content=text, metadata=metadata, id=identifier)
                     for text, metadata, identifier in zip(data["documents"], data["metadatas"], data["ids"])]
        tokens = [lexical_tokens(document.page_content) for document in documents]
        query = lexical_tokens(question)
        scores = BM25Plus(tokens).get_scores(query) if tokens and query and any(tokens) else []
        query_terms = set(query)
        ranked = sorted(range(len(scores)), key=lambda index: scores[index], reverse=True)
        lexical = [documents[index] for index in ranked
                   if query_terms.intersection(tokens[index])][:20]
    except (AttributeError, KeyError, TypeError):
        lexical = []
    # Reciprocal-rank fusion avoids comparing unrelated vector/BM25 score scales.
    scores, by_id = {}, {}
    for ranking in (dense, lexical):
        for rank, document in enumerate(ranking, start=1):
            identifier = document.metadata.get("chunk_id") or document.id or document.page_content
            by_id[identifier] = document
            scores[identifier] = scores.get(identifier, 0.0) + 1.0 / (60 + rank)
    return [by_id[key] for key in sorted(scores, key=scores.get, reverse=True)[:settings.top_k]]
