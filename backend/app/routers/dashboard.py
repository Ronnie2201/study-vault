from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Deadline, Note, Subject, User
from ..schemas import DashboardResponse, DeadlineSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardResponse)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return counts and the next five incomplete deadlines for the current user."""
    subject_ids = db.query(Subject.id).filter(Subject.user_id == current_user.id)
    subject_count = subject_ids.count()
    note_count = (
        db.query(func.count(Note.id))
        .join(Subject, Note.subject_id == Subject.id)
        .filter(Subject.user_id == current_user.id)
        .scalar()
    )

    now = datetime.now(UTC)
    deadline_query = (
        db.query(Deadline, Subject.name.label("subject_name"))
        .join(Subject, Deadline.subject_id == Subject.id)
        .filter(
            Subject.user_id == current_user.id,
            Deadline.is_completed.is_(False),
            Deadline.due_date >= now,
        )
    )
    upcoming_count = deadline_query.count()
    upcoming = deadline_query.order_by(Deadline.due_date.asc()).limit(5).all()

    return DashboardResponse(
        subject_count=subject_count,
        note_count=note_count or 0,
        upcoming_deadline_count=upcoming_count,
        upcoming_deadlines=[
            DeadlineSummary(
                id=deadline.id,
                title=deadline.title,
                due_date=deadline.due_date,
                type=deadline.type,
                subject_id=deadline.subject_id,
                subject_name=subject_name,
            )
            for deadline, subject_name in upcoming
        ],
    )
