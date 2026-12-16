"""DocumentChunk — master §A (chunking unit; offsets recorded).

`text_hash` is derived from `text` (master §2.4) so stored chunks cannot be
silently altered without breaking the hash.
"""

from __future__ import annotations

import time
from typing import Optional

from pydantic import BaseModel, Field, model_validator

from ..ids import sha256_of


class DocumentChunk(BaseModel):
    chunk_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_version: str = Field(min_length=1, pattern=r"^v\d+(\.\d+)*$")
    section: Optional[str] = Field(None, min_length=1)
    page_number: Optional[int] = Field(None, ge=1)
    chunk_index: int = Field(ge=0)
    text: str = Field(min_length=1)
    start_offset: Optional[int] = Field(None, ge=0)
    end_offset: Optional[int] = Field(None, ge=0)
    text_hash: str = Field(min_length=64, max_length=64)
    vector_id: Optional[str] = Field(None, description="FAISS/Chroma id once indexed")
    created_at: int = Field(default_factory=lambda: int(time.time()))

    @model_validator(mode="after")
    def _hash_consistency(self) -> "DocumentChunk":
        if self.text_hash != sha256_of(self.text):
            raise ValueError("text_hash does not match chunk text")
        return self
