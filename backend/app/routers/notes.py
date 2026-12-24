from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import LibraryPDF, Note, PersonalPDF, Subject, User
from ..pagination import PaginationParams, paginate
from ..schemas import (
    NoteCreate,
    NoteResponse,
    NoteUpdate,
    PaginatedResponse,
)
from .subjects import get_user_subject_or_404

router = APIRouter(tags=["notes"])


def validate_note_pdf_source(
    subject: Subject,
    library_pdf_id: str | None,
    personal_pdf_id: int | None,
    user: User,
    db: Session,
) -> None:
    if library_pdf_id is not None:
        pdf = db.get(LibraryPDF, library_pdf_id)
        if pdf is None or all(linked.id != subject.id for linked in pdf.subjects):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="PDF is not linked to this subject",
            )
    if personal_pdf_id is not None:
        pdf = (
            db.query(PersonalPDF)
            .filter(
                PersonalPDF.id == personal_pdf_id,
                PersonalPDF.user_id == user.id,
                PersonalPDF.subject_id == subject.id,
            )
            .first()
        )
        if pdf is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="PDF not found in this subject",
            )


def get_user_note_or_404(
    note_id: int,
    user: User,
    db: Session,
) -> Note:
    """Fetch a note by ID, ensuring it belongs to a subject owned by user."""
    note = (
        db.query(Note)
        .join(Subject, Note.subject_id == Subject.id)
        .filter(Note.id == note_id, Subject.user_id == user.id)
        .first()
    )
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )
    return note


@router.get("/subjects/{subject_id}/notes", response_model=PaginatedResponse)
async def list_notes(
    subject_id: int,
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all notes for a specific subject."""
    subject = get_user_subject_or_404(subject_id, current_user, db)
    query = (
        db.query(Note)
        .filter(Note.subject_id == subject.id)
        .order_by(Note.updated_at.desc())
    )
    return paginate(query, pagination, NoteResponse)


@router.post(
    "/subjects/{subject_id}/notes",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_note(
    subject_id: int,
    note_data: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new note within a subject."""
    subject = get_user_subject_or_404(subject_id, current_user, db)
    validate_note_pdf_source(
        subject,
        note_data.library_pdf_id,
        note_data.personal_pdf_id,
        current_user,
        db,
    )

    new_note = Note(
        subject_id=subject.id,
        title=note_data.title,
        content=note_data.content,
        library_pdf_id=note_data.library_pdf_id,
        personal_pdf_id=note_data.personal_pdf_id,
        page_number=note_data.page_number,
    )
    db.add(new_note)
    db.commit()
    db.refresh(new_note)
    return new_note


@router.get("/notes/{note_id}", response_model=NoteResponse)
async def get_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a single note by ID."""
    return get_user_note_or_404(note_id, current_user, db)


@router.patch("/notes/{note_id}", response_model=NoteResponse)
async def update_note(
    note_id: int,
    note_data: NoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a note."""
    note = get_user_note_or_404(note_id, current_user, db)

    update_data = note_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(note, field, value)

    db.commit()
    db.refresh(note)
    return note


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a note."""
    note = get_user_note_or_404(note_id, current_user, db)
    db.delete(note)
    db.commit()
    return None
