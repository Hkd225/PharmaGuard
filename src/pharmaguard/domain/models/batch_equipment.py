"""Batch & Equipment — master §6.

Both records can be linked to deviations/investigations (`investigation_ids`).
Data is read-only for the investigation workflow.
"""

from __future__ import annotations

import time
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class Batch(BaseModel):
    batch_id: str = Field(min_length=1)
    batch_number: str = Field(min_length=1)
    product: Optional[str] = None
    manufacturer: Optional[str] = None
    status: Literal["active", "on_hold", "completed", "rejected"] = "active"
    investigation_ids: List[str] = Field(default_factory=list)
    created_at: int = Field(default_factory=lambda: int(time.time()))
    updated_at: int = Field(default_factory=lambda: int(time.time()))


class Equipment(BaseModel):
    equipment_id: str = Field(min_length=1)
    equipment_number: str = Field(min_length=1)
    equipment_type: str = Field(min_length=1)
    location: Optional[str] = None
    serial_number: Optional[str] = None
    status: Literal["operational", "maintenance", "decommissioned"] = "operational"
    deviation_ids: List[str] = Field(default_factory=list)
    investigation_ids: List[str] = Field(default_factory=list)
    created_at: int = Field(default_factory=lambda: int(time.time()))
    updated_at: int = Field(default_factory=lambda: int(time.time()))
