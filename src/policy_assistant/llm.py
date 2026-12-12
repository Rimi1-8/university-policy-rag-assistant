"""Local Qwen generation through the project-managed Ollama service."""
from langchain_ollama import ChatOllama
from .config import Settings
from .schemas import ModelAnswer

def create_llm(settings: Settings):
    return ChatOllama(
        model=settings.model, base_url=settings.ollama_url,
        reasoning=False, temperature=0.7, top_p=0.8, top_k=20,
        num_ctx=settings.context_tokens, num_predict=settings.output_tokens,
        num_gpu=0, keep_alive="5m", format=ModelAnswer.model_json_schema(),
        client_kwargs={"timeout": settings.request_timeout, "trust_env": False},
    )
