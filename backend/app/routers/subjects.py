from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Subject, User
from ..pagination import PaginationParams, paginate
from ..schemas import (
    PaginatedResponse,
    SubjectCreate,
    SubjectResponse,
    SubjectUpdate,
)

router = APIRouter(prefix="/subjects", tags=["subjects"])


def get_user_subject_or_404(
    subject_id: int,
    user: User,
    db: Session,
) -> Subject:
    """
    Helper: Fetch a subject by ID, ensuring it belongs to the given user.
    Raises 404 if not found or not owned by user.
    """
    subject = (
        db.query(Subject)
        .filter(Subject.id == subject_id, Subject.user_id == user.id)
        .first()
    )
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found",
        )
    return subject


@router.get("/", response_model=PaginatedResponse)
async def list_subjects(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all subjects belonging to the current user, paginated."""
    query = (
        db.query(Subject)
        .filter(Subject.user_id == current_user.id)
        .order_by(Subject.created_at.desc())
    )
    return paginate(query, pagination, SubjectResponse)


@router.post("/", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
async def create_subject(
    subject_data: SubjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new subject for the current user."""
    new_subject = Subject(
        user_id=current_user.id,
        name=subject_data.name,
        code=subject_data.code,
        color=subject_data.color,
    )
    db.add(new_subject)
    db.commit()
    db.refresh(new_subject)
    return new_subject


@router.get("/{subject_id}", response_model=SubjectResponse)
async def get_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a single subject by ID."""
    return get_user_subject_or_404(subject_id, current_user, db)


@router.patch("/{subject_id}", response_model=SubjectResponse)
async def update_subject(
    subject_id: int,
    subject_data: SubjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a subject. Only provided fields are changed."""
    subject = get_user_subject_or_404(subject_id, current_user, db)

    # Only update fields that were provided
    update_data = subject_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(subject, field, value)

    db.commit()
    db.refresh(subject)
    return subject


@router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a subject. Cascades to notes and deadlines."""
    subject = get_user_subject_or_404(subject_id, current_user, db)
    db.delete(subject)
    db.commit()
    return None
