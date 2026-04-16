"""
ORM models for the Data Structure Management Service.

Design decisions:
- UUIDs as primary keys: portable across environments, safe to expose in URLs.
- Dataset.name has a unique constraint enforced at the DB level.
- DataElement.name is unique *within* a dataset (composite unique constraint).
- Cascade delete on DataElement when parent Dataset is removed.
- FK pragma is enabled for SQLite so ON DELETE CASCADE is honoured.
- DataType is a native Python enum stored as a VARCHAR column so the DB is
  readable without mapping tables and remains extensible.
- is_pii / retention_days support compliance and data-lifecycle tracking.
"""
import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DataType(str, enum.Enum):
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    EMAIL = "email"
    PHONE = "phone"


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    data_elements = relationship(
        "DataElement",
        back_populates="dataset",
        cascade="all, delete-orphan",
        lazy="selectin",  # single extra query, avoids N+1 on list endpoints
        order_by="DataElement.created_at",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Dataset id={self.id!r} name={self.name!r}>"


class DataElement(Base):
    __tablename__ = "data_elements"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(
        String(36),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(String(255), nullable=False)
    data_type = Column(SAEnum(DataType), nullable=False)
    description = Column(Text, nullable=True)
    is_required = Column(Boolean, default=False, nullable=False)
    is_pii = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="Marks element as Personally Identifiable Information",
    )
    retention_days = Column(
        Integer,
        nullable=True,
        comment="How long (in days) data in this element should be retained",
    )
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    dataset = relationship("Dataset", back_populates="data_elements")

    __table_args__ = (
        UniqueConstraint("dataset_id", "name", name="uq_element_name_per_dataset"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<DataElement id={self.id!r} name={self.name!r} dataset_id={self.dataset_id!r}>"
