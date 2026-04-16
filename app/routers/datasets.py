from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.dataset import Dataset
from app.schemas.dataset import DatasetCreate, DatasetDetailResponse, DatasetResponse

router = APIRouter(prefix="/datasets", tags=["Datasets"])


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


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/",
    response_model=DatasetDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a dataset",
    description="Creates a new dataset. Dataset names must be globally unique.",
)
def create_dataset(payload: DatasetCreate, db: Session = Depends(get_db)):
    dataset = Dataset(**payload.model_dump())
    db.add(dataset)
    try:
        db.commit()
        db.refresh(dataset)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A dataset named '{payload.name}' already exists.",
        )
    return dataset


@router.get(
    "/",
    response_model=List[DatasetResponse],
    summary="List all datasets",
    description="Returns all datasets ordered by creation date (newest first). Supports optional name search.",
)
def list_datasets(
    search: Optional[str] = Query(
        None, description="Case-insensitive substring match on dataset name"
    ),
    db: Session = Depends(get_db),
):
    query = db.query(Dataset)
    if search:
        query = query.filter(Dataset.name.ilike(f"%{search}%"))
    return query.order_by(Dataset.created_at.desc()).all()


@router.get(
    "/{dataset_id}",
    response_model=DatasetDetailResponse,
    summary="Retrieve a dataset",
    description="Returns a dataset along with all of its data elements.",
)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    return _get_dataset_or_404(dataset_id, db)


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a dataset",
    description="Deletes a dataset and all its data elements (cascade).",
)
def delete_dataset(dataset_id: str, db: Session = Depends(get_db)):
    dataset = _get_dataset_or_404(dataset_id, db)
    db.delete(dataset)
    db.commit()
