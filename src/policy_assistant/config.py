"""Settings shared by the Windows launcher and containers."""
from functools import lru_cache
from pathlib import Path
import os
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(os.environ.get("RAG_PROJECT_ROOT", Path(__file__).resolve().parents[2])).resolve()

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAG_", env_file=PROJECT_ROOT / ".env", extra="ignore")
    project_root: Path = PROJECT_ROOT
    model: str = "qwen3:1.7b"
    ollama_url: str = "http://127.0.0.1:11435"
    context_tokens: int = 2048
    output_tokens: int = 320
    top_k: int = 4
    min_similarity: float = 0.20
    max_files: int = 10
    max_upload_mb: int = 40
    max_pages: int = 300
    chunk_tokens: int = 180
    chunk_overlap: int = 30
    request_timeout: float = 300.0
    ocr_enabled: bool = True
    ocr_min_native_chars: int = 40
    ocr_scale: float = 2.5
    ocr_max_dimension: int = 2400
    ocr_min_confidence: float = 0.5

    @property
    def embedding_path(self) -> Path:
        return self.project_root / "models/embeddings/all-MiniLM-L6-v2"

    @property
    def tokenizer_path(self) -> Path:
        return self.project_root / "models/tokenizers/qwen3"

    @property
    def data_path(self) -> Path:
        return self.project_root / "data"

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
