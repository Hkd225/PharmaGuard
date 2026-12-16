"""Document & DocumentVersion — master §6 (aggregate root + immutable versions).

Convention (master §8): `DocumentVersion` rows are append-only; a new upload
creates a NEW version string rather than mutating a stored one. `status`
transitions only through human action (`approved_by`) — never by the agent
pipeline. `is_authoritative_sop` is a derived property: an uploaded document
is never an authoritative SOP until a human approves it (master §8).
"""

from __future__ import annotations

import time
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..enums import DocumentStatus, DocumentType
from ..ids import version_sort_key


class DocumentVersion(BaseModel):
    """A stored version of a document.

    `sha256` is mandatory and must match the 64-hex pattern. It is derived
    per master §2.4 so two identical stored payloads have one identity.
    """

    model_config = ConfigDict(frozen=True)  # versions are immutable records

    document_id: str = Field(min_length=1)
    version: str = Field(min_length=1, pattern=r"^v\d+(\.\d+)*$")
    status: DocumentStatus = DocumentStatus.DRAFT
    title: str = Field(min_length=1)
    doc_type: DocumentType = DocumentType.OTHER
    source_path: str = Field(min_length=1, description="Original upload path (never modified)")
    storage_path: str = Field(min_length=1, description="Archived path (master data)")
    sha256: str = Field(min_length=64, max_length=64)
    byte_size: int = Field(ge=0)
    page_count: Optional[int] = Field(None, ge=0)
    section_count: Optional[int] = Field(None, ge=0)
    extracted_text_path: Optional[str] = None
    effective_start: Optional[str] = None
    effective_end: Optional[str] = None
    approved_by: Optional[str] = None  # human actor id — required when approved
    approved_at: Optional[int] = None
    rejected_by: Optional[str] = None
    rejected_at: Optional[int] = None
    created_at: int = Field(default_factory=lambda: int(time.time()))
    modified_at: int = Field(default_factory=lambda: int(time.time()))

    @field_validator("sha256", mode="before")
    @classmethod
    def _normalize_sha256(cls, v: object) -> str:
        if not isinstance(v, str):
            raise ValueError("sha256 must be a 64-char hex string")
        v = v.lower()
        if len(v) != 64 or any(c not in "0123456789abcdef" for c in v):
            raise ValueError("sha256 must be exactly 64 lowercase hex chars")
        return v

    @model_validator(mode="after")
    def _approval_consistency(self) -> "DocumentVersion":
        if self.status == DocumentStatus.APPROVED and not self.approved_by:
            raise ValueError("approved versions must carry approved_by")
        if self.approved_by and self.status != DocumentStatus.APPROVED:
            raise ValueError("approved_by set without APPROVED status")
        return self


class Document(BaseModel):
    """Master §6 `Document` — classified only by humans (master §8)."""

    document_id: str = Field(min_length=1)
    name: str = Field(min_length=1, description="Upload filename")
    title: str = Field(min_length=1)
    doc_type: DocumentType = DocumentType.OTHER
    owner_role: str = Field(min_length=1, description="Role allowed to access (RBAC)")
    tags: List[str] = Field(default_factory=list)
    versions: List[DocumentVersion] = Field(default_factory=list)
    status: DocumentStatus = DocumentStatus.DRAFT
    created_at: int = Field(default_factory=lambda: int(time.time()))
    updated_at: int = Field(default_factory=lambda: int(time.time()))

    @field_validator("versions", mode="after")
    @classmethod
    def _unique_versions(cls, v: List[DocumentVersion]) -> List[DocumentVersion]:
        seen = set()
        for ver in v:
            if ver.version in seen:
                raise ValueError(f"duplicate document version '{ver.version}'")
            seen.add(ver.version)
        return v

    @property
    def approved_version(self) -> Optional[DocumentVersion]:
        """The human-approved version, if any (master §8)."""
        for ver in self.versions:
            if ver.status == DocumentStatus.APPROVED:
                return ver
        return None

    @property
    def current_version(self) -> Optional[DocumentVersion]:
        """Latest version by GMP version sort (not necessarily approved)."""
        if not self.versions:
            return None
        return max(self.versions, key=lambda v: version_sort_key(v.version))

    @property
    def is_authoritative_sop(self) -> bool:
        """Derived: uploads are NEVER authoritative; only approved SOPs are
        (master §8, §2.6 — no fabricated SOP classification)."""
        return self.doc_type == DocumentType.SOP and self.approved_version is not None
