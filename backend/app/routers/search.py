from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, literal_column, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Note, Subject, User
from ..pagination import PaginationParams
from ..schemas import NoteSearchResult, PaginatedResponse

router = APIRouter(prefix="/search", tags=["search"])


@router.get("/notes", response_model=PaginatedResponse)
async def search_notes(
    q: str = Query(min_length=1, max_length=200),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search the current user's note titles and contents."""
    query = (
        db.query(Note, Subject.name.label("subject_name"))
        .join(Subject, Note.subject_id == Subject.id)
        .filter(Subject.user_id == current_user.id)
    )

    if db.get_bind().dialect.name == "postgresql":
        search_vector = func.to_tsvector(
            "english", Note.title + literal_column("' '") + Note.content
        )
        query = query.filter(search_vector.op("@@")(func.plainto_tsquery("english", q)))
        query = query.order_by(
            func.ts_rank(
                search_vector, func.plainto_tsquery("english", q)
            ).desc(),
            Note.updated_at.desc(),
        )
    else:
        term = f"%{q}%"
        query = query.filter(
            or_(Note.title.ilike(term), Note.content.ilike(term))
        ).order_by(Note.updated_at.desc())

    total = query.count()
    matches = query.offset(pagination.offset).limit(pagination.page_size).all()
    total_pages = (total + pagination.page_size - 1) // pagination.page_size
    return {
        "items": [
            NoteSearchResult(
                id=note.id,
                subject_id=note.subject_id,
                title=note.title,
                content=note.content,
                created_at=note.created_at,
                updated_at=note.updated_at,
                subject_name=subject_name,
            )
            for note, subject_name in matches
        ],
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "total_pages": total_pages,
    }
