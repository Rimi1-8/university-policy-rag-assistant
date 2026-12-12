"""Data structures at the boundaries between application stages."""
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

@dataclass(frozen=True)
class Upload:
    filename: str
    content: bytes

@dataclass(frozen=True)
class Corpus:
    index_path: Path
    corpus_id: str
    files: int
    pages: int
    chunks: int

class ModelAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["answered", "insufficient_evidence"]
    answer: str = Field(min_length=1)
    citations: list[str] = Field(default_factory=list)

class Citation(BaseModel):
    source_id: str
    filename: str
    section: str
    pages: list[int]
    page_labels: list[str]
    excerpt: str

class Answer(BaseModel):
    status: Literal["answered", "insufficient_evidence", "needs_clarification"]
    answer: str
    sources: list[Citation] = Field(default_factory=list)
    retrieved_contexts: list[str] = Field(default_factory=list)
    retrieved_ids: list[str] = Field(default_factory=list)
    elapsed_seconds: float = 0.0
    query_context: dict[str, str | int | bool] = Field(default_factory=dict)

class AssistantError(Exception):
    """An actionable error safe to show in the UI."""
