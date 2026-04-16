from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.dataset import DataElement, DataType, Dataset
from app.schemas.dataset import DataElementCreate, DataElementResponse

router = APIRouter(
    prefix="/datasets/{dataset_id}/elements",
    tags=["Data Elements"],
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_dataset_or_404(dataset_id: str, db: Session) -> Dataset:
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found."
        )
    return dataset


def _get_element_or_404(element_id: str, dataset_id: str, db: Session) -> DataElement:
    element = (
        db.query(DataElement)
        .filter(DataElement.id == element_id, DataElement.dataset_id == dataset_id)
        .first()
    )
    if not element:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Data element not found."
        )
    return element


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/",
    response_model=DataElementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a data element to a dataset",
    description=(
        "Adds a new data element to the specified dataset. "
        "Element names must be unique within a dataset."
    ),
)
def add_data_element(
    dataset_id: str,
    payload: DataElementCreate,
    db: Session = Depends(get_db),
):
    _get_dataset_or_404(dataset_id, db)  # validates parent exists
    element = DataElement(dataset_id=dataset_id, **payload.model_dump())
    db.add(element)
    try:
        db.commit()
        db.refresh(element)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A data element named '{payload.name}' already exists in this dataset.",
        )
    return element


@router.get(
    "/",
    response_model=List[DataElementResponse],
    summary="List data elements",
    description="Returns all data elements for a dataset. Supports filtering by type, PII flag, and name search.",
)
def list_data_elements(
    dataset_id: str,
    search: Optional[str] = Query(None, description="Case-insensitive name filter"),
    data_type: Optional[DataType] = Query(None, description="Filter by data type"),
    is_pii: Optional[bool] = Query(None, description="Filter by PII classification"),
    is_required: Optional[bool] = Query(None, description="Filter by required flag"),
    db: Session = Depends(get_db),
):
    _get_dataset_or_404(dataset_id, db)
    query = db.query(DataElement).filter(DataElement.dataset_id == dataset_id)
    if search:
        query = query.filter(DataElement.name.ilike(f"%{search}%"))
    if data_type is not None:
        query = query.filter(DataElement.data_type == data_type)
    if is_pii is not None:
        query = query.filter(DataElement.is_pii == is_pii)
    if is_required is not None:
        query = query.filter(DataElement.is_required == is_required)
    return query.order_by(DataElement.created_at.asc()).all()


@router.get(
    "/{element_id}",
    response_model=DataElementResponse,
    summary="Retrieve a data element",
)
def get_data_element(
    dataset_id: str, element_id: str, db: Session = Depends(get_db)
):
    _get_dataset_or_404(dataset_id, db)
    return _get_element_or_404(element_id, dataset_id, db)


@router.delete(
    "/{element_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a data element",
)
def delete_data_element(
    dataset_id: str, element_id: str, db: Session = Depends(get_db)
):
    _get_dataset_or_404(dataset_id, db)
    element = _get_element_or_404(element_id, dataset_id, db)
    db.delete(element)
    db.commit()
