"""Load downloaded models and tokenizers without network access."""
from functools import lru_cache
from pathlib import Path
from .schemas import AssistantError

@lru_cache(maxsize=2)
def embedding_tokenizer(path: str):
    from transformers import AutoTokenizer
    if not (Path(path) / "config.json").is_file():
        raise AssistantError("The embedding model is missing. Run the project setup first.")
    return AutoTokenizer.from_pretrained(path, local_files_only=True)

@lru_cache(maxsize=2)
def generation_tokenizer(path: str):
    from transformers import AutoTokenizer
    if not (Path(path) / "tokenizer.json").is_file():
        raise AssistantError("The Qwen tokenizer is missing. Run the project setup first.")
    return AutoTokenizer.from_pretrained(path, local_files_only=True)

@lru_cache(maxsize=2)
def load_embeddings(path: str):
    from langchain_huggingface import HuggingFaceEmbeddings
    import torch
    torch.set_num_threads(2)
    return HuggingFaceEmbeddings(
        model_name=path, model_kwargs={"device": "cpu", "local_files_only": True},
        encode_kwargs={"normalize_embeddings": True, "batch_size": 8},
    )
