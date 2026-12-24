from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import Response as PDFResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Note, PDFReadingProgress, PersonalPDF, User
from ..pdf_matching import AUTO_ASSIGN_CONFIDENCE, classify_personal_pdf
from ..schemas import (
    PDFReadingProgressResponse,
    PDFReadingProgressUpdate,
    PersonalPDFResponse,
)
from ..storage import delete_upload, load_upload, save_upload
from .subjects import get_user_subject_or_404

router = APIRouter(tags=["personal PDFs"])


def get_user_personal_pdf_or_404(pdf_id: int, user: User, db: Session) -> PersonalPDF:
    pdf = (
        db.query(PersonalPDF)
        .filter(PersonalPDF.id == pdf_id, PersonalPDF.user_id == user.id)
        .first()
    )
    if pdf is None:
        raise HTTPException(status_code=404, detail="PDF not found")
    return pdf


@router.post(
    "/personal-pdfs/inbox",
    response_model=PersonalPDFResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_personal_pdf(
    response: Response,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = Path((file.filename or "").replace("\\", "/")).name
    if (
        Path(filename).suffix.casefold() != ".pdf"
        or file.content_type != "application/pdf"
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF files can be added to the personal library",
        )

    content = await file.read(settings.max_upload_size_bytes + 1)
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the maximum upload size",
        )
    if not content or b"%PDF-" not in content[:1024]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded file is not a valid PDF",
        )

    digest = hashlib.sha256(content).hexdigest()
    existing = (
        db.query(PersonalPDF)
        .filter(PersonalPDF.user_id == current_user.id, PersonalPDF.sha256 == digest)
        .first()
    )
    if existing is not None:
        response.status_code = status.HTTP_200_OK
        return existing

    match = classify_personal_pdf(filename, content, current_user, db)
    auto_assigned = (
        match.subject is not None
        and match.confidence is not None
        and match.confidence >= AUTO_ASSIGN_CONFIDENCE
    )
    storage_key = f"{uuid4().hex}.pdf"
    save_upload(storage_key, content)

    pdf = PersonalPDF(
        user_id=current_user.id,
        subject_id=match.subject.id if auto_assigned and match.subject else None,
        suggested_subject_id=match.subject.id if match.subject else None,
        filename=filename,
        storage_key=storage_key,
        size_bytes=len(content),
        sha256=digest,
        classification_confidence=match.confidence,
        classification_reason=match.reason,
    )
    db.add(pdf)
    try:
        db.commit()
        db.refresh(pdf)
    except Exception:
        db.rollback()
        delete_upload(storage_key)
        raise
    return pdf


@router.get(
    "/personal-pdfs/inbox",
    response_model=list[PersonalPDFResponse],
)
async def list_personal_pdf_inbox(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(PersonalPDF)
        .filter(
            PersonalPDF.user_id == current_user.id, PersonalPDF.subject_id.is_(None)
        )
        .order_by(PersonalPDF.created_at.desc())
        .all()
    )


@router.get(
    "/subjects/{subject_id}/personal-pdfs",
    response_model=list[PersonalPDFResponse],
)
async def list_subject_personal_pdfs(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject = get_user_subject_or_404(subject_id, current_user, db)
    return (
        db.query(PersonalPDF)
        .filter(
            PersonalPDF.user_id == current_user.id,
            PersonalPDF.subject_id == subject.id,
        )
        .order_by(PersonalPDF.created_at.desc())
        .all()
    )


@router.post(
    "/personal-pdfs/{pdf_id}/assign/{subject_id}",
    response_model=PersonalPDFResponse,
)
async def assign_personal_pdf(
    pdf_id: int,
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pdf = get_user_personal_pdf_or_404(pdf_id, current_user, db)
    subject = get_user_subject_or_404(subject_id, current_user, db)
    pdf.subject_id = subject.id
    pdf.suggested_subject_id = subject.id
    pdf.classification_confidence = 1
    pdf.classification_reason = "user_selected"
    db.query(Note).filter(Note.personal_pdf_id == pdf.id).update(
        {Note.subject_id: subject.id}, synchronize_session=False
    )
    db.commit()
    db.refresh(pdf)
    return pdf


@router.get("/personal-pdfs/{pdf_id}/content")
async def read_personal_pdf(
    pdf_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pdf = get_user_personal_pdf_or_404(pdf_id, current_user, db)
    try:
        content = load_upload(pdf.storage_key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="PDF file not found") from exc
    return PDFResponse(
        content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(pdf.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.get(
    "/personal-pdfs/{pdf_id}/progress",
    response_model=PDFReadingProgressResponse,
)
async def get_personal_pdf_progress(
    pdf_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_personal_pdf_or_404(pdf_id, current_user, db)
    progress = (
        db.query(PDFReadingProgress)
        .filter(
            PDFReadingProgress.user_id == current_user.id,
            PDFReadingProgress.personal_pdf_id == pdf_id,
        )
        .first()
    )
    return {"page_number": progress.page_number if progress else 1}


@router.put(
    "/personal-pdfs/{pdf_id}/progress",
    response_model=PDFReadingProgressResponse,
)
async def save_personal_pdf_progress(
    pdf_id: int,
    progress_data: PDFReadingProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_personal_pdf_or_404(pdf_id, current_user, db)
    progress = (
        db.query(PDFReadingProgress)
        .filter(
            PDFReadingProgress.user_id == current_user.id,
            PDFReadingProgress.personal_pdf_id == pdf_id,
        )
        .first()
    )
    if progress is None:
        progress = PDFReadingProgress(
            user_id=current_user.id,
            personal_pdf_id=pdf_id,
            page_number=progress_data.page_number,
        )
        db.add(progress)
    else:
        progress.page_number = progress_data.page_number
    db.commit()
    return {"page_number": progress.page_number}


@router.delete(
    "/personal-pdfs/{pdf_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_personal_pdf(
    pdf_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pdf = get_user_personal_pdf_or_404(pdf_id, current_user, db)
    storage_key = pdf.storage_key
    db.query(Note).filter(Note.personal_pdf_id == pdf.id).update(
        {Note.personal_pdf_id: None}, synchronize_session=False
    )
    db.delete(pdf)
    db.commit()
    delete_upload(storage_key)
    return None
