from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Deadline, Subject, User
from ..pagination import PaginationParams, paginate
from ..schemas import (
    DeadlineCreate,
    DeadlineResponse,
    DeadlineUpdate,
    PaginatedResponse,
)
from .subjects import get_user_subject_or_404

router = APIRouter(tags=["deadlines"])


def get_user_deadline_or_404(
    deadline_id: int,
    user: User,
    db: Session,
) -> Deadline:
    """Fetch a deadline by ID, ensuring ownership through subject."""
    deadline = (
        db.query(Deadline)
        .join(Subject, Deadline.subject_id == Subject.id)
        .filter(Deadline.id == deadline_id, Subject.user_id == user.id)
        .first()
    )
    if deadline is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deadline not found",
        )
    return deadline


@router.get("/subjects/{subject_id}/deadlines", response_model=PaginatedResponse)
async def list_deadlines(
    subject_id: int,
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all deadlines for a specific subject, ordered by due date."""
    subject = get_user_subject_or_404(subject_id, current_user, db)
    query = (
        db.query(Deadline)
        .filter(Deadline.subject_id == subject.id)
        .order_by(Deadline.due_date.asc())
    )
    return paginate(query, pagination, DeadlineResponse)


@router.post(
    "/subjects/{subject_id}/deadlines",
    response_model=DeadlineResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_deadline(
    subject_id: int,
    deadline_data: DeadlineCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new deadline within a subject."""
    subject = get_user_subject_or_404(subject_id, current_user, db)

    new_deadline = Deadline(
        subject_id=subject.id,
        title=deadline_data.title,
        due_date=deadline_data.due_date,
        type=deadline_data.type,
    )
    db.add(new_deadline)
    db.commit()
    db.refresh(new_deadline)
    return new_deadline


@router.get("/deadlines/{deadline_id}", response_model=DeadlineResponse)
async def get_deadline(
    deadline_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a single deadline by ID."""
    return get_user_deadline_or_404(deadline_id, current_user, db)


@router.patch("/deadlines/{deadline_id}", response_model=DeadlineResponse)
async def update_deadline(
    deadline_id: int,
    deadline_data: DeadlineUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a deadline."""
    deadline = get_user_deadline_or_404(deadline_id, current_user, db)

    update_data = deadline_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(deadline, field, value)

    db.commit()
    db.refresh(deadline)
    return deadline


@router.delete("/deadlines/{deadline_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_deadline(
    deadline_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a deadline."""
    deadline = get_user_deadline_or_404(deadline_id, current_user, db)
    db.delete(deadline)
    db.commit()
    return None
