"""
Pydantic v2 schemas for request validation and response serialisation.

Separate Create / Response shapes keep the API contract explicit:
- Create schemas contain only fields the client supplies.
- Response schemas add server-generated fields (id, timestamps).
- DatasetDetailResponse extends DatasetResponse with nested elements so
  the list endpoint stays lightweight while the detail endpoint is rich.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.dataset import DataType


# ---------------------------------------------------------------------------
# Data Element
# ---------------------------------------------------------------------------


class DataElementBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, examples=["email"])
    data_type: DataType = Field(..., examples=[DataType.EMAIL])
    description: Optional[str] = Field(None, examples=["Customer email address"])
    is_required: bool = Field(False, description="Whether the element must always have a value")
    is_pii: bool = Field(
        False,
        description="Whether this element contains Personally Identifiable Information",
    )
    retention_days: Optional[int] = Field(
        None,
        gt=0,
        description="Data retention period in days. Null means indefinite retention.",
        examples=[365],
    )


class DataElementCreate(DataElementBase):
    """Payload accepted when adding a data element to a dataset."""


class DataElementResponse(DataElementBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Dataset
# ---------------------------------------------------------------------------


class DatasetBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, examples=["Customer"])
    description: Optional[str] = Field(
        None, examples=["Stores customer master data records"]
    )


class DatasetCreate(DatasetBase):
    """Payload accepted when creating a dataset."""


class DatasetResponse(DatasetBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime


class DatasetDetailResponse(DatasetResponse):
    """Dataset response that includes all nested data elements."""

    data_elements: List[DataElementResponse] = []
