"""Deviation — master §6/§A.

Deviation rows are linked to their investigation; the investigation drives
the investigation lifecycle (master §5).
"""

from __future__ import annotations

import time
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Deviation(BaseModel):
    deviation_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1)
    deviation_type: Literal[
        "out_of_specification", "out_of_trend", "nonconformance", "deviation", "other"
    ] = "deviation"
    description: str = Field(min_length=1)
    severity: int = Field(default=3, ge=1, le=5, description="1=low … 5=critical")
    observed_at: Optional[int] = Field(None, description="epoch seconds")
    detected_by: Optional[str] = None
    status: Literal["reported", "investigating", "resolved", "closed"] = "reported"
    notes: Optional[str] = None
    created_at: int = Field(default_factory=lambda: int(time.time()))
    updated_at: int = Field(default_factory=lambda: int(time.time()))
