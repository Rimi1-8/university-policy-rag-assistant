"""The entry point shared by Streamlit and evaluation."""
import logging
from threading import Lock
from time import perf_counter
import httpx
from .embeddings import generation_tokenizer, load_embeddings
from .llm import create_llm
from .fees import answer_complete_fees
from .pipeline import PolicyPipeline
from .schemas import AssistantError
from .vector_store import index_uploads, open_store

logger = logging.getLogger(__name__)

class AssistantService:
    def __init__(self, settings):
        self.settings = settings
        self._index_lock = Lock()
        self._generation_lock = Lock()

    def index(self, uploads, session_id, on_progress=None):
        with self._index_lock:
            return index_uploads(uploads, session_id, self.settings, on_progress=on_progress)

    def ask(self, corpus, question, programme=None, academic_year=None, query_context=None):
        if not question.strip() or len(question) > 1200:
            raise AssistantError("Enter a question between 1 and 1,200 characters.")
        start = perf_counter()
        store = open_store(corpus.index_path, load_embeddings(str(self.settings.embedding_path)))
        fee_result = answer_complete_fees(store, question, query_context, programme, academic_year)
        if fee_result is not None:
            return fee_result.model_copy(update={"elapsed_seconds": round(perf_counter() - start, 2)})
        try:
            with httpx.Client(timeout=5, trust_env=False) as client:
                response = client.get(self.settings.ollama_url + "/api/tags")
                response.raise_for_status()
                names = {model["name"] for model in response.json().get("models", [])}
            if self.settings.model not in names:
                raise AssistantError("The Qwen model is missing. Run the project setup first.")
        except httpx.HTTPError as exc:
            raise AssistantError("Qwen is unavailable. Start the project with Start.bat, then try again.") from exc
        start = perf_counter()
        try:
            pipeline = PolicyPipeline(
                store,
                create_llm(self.settings), generation_tokenizer(str(self.settings.tokenizer_path)), self.settings,
            )
            with self._generation_lock:
                result = pipeline.invoke(question, programme, academic_year, query_context=query_context)
            return result.model_copy(update={"elapsed_seconds": round(perf_counter() - start, 2)})
        except AssistantError:
            raise
        except Exception as exc:
            logger.exception("Question answering failed")
            raise AssistantError("A reliable answer could not be generated. Try a shorter, more specific question.") from exc
