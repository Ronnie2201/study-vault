from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..course_catalog import COURSES
from ..database import get_db
from ..deps import get_current_user
from ..models import LibraryPDF, Note, PDFReadingProgress, Subject, User
from ..schemas import (
    LibraryPDFResponse,
    PDFReadingProgressResponse,
    PDFReadingProgressUpdate,
    SubjectLibraryPDFResponse,
)
from .subjects import get_user_subject_or_404

router = APIRouter(prefix="/library", tags=["library"])

IGNORED_TOKENS = {
    "1",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "a",
    "an",
    "and",
    "for",
    "i",
    "ii",
    "iii",
    "in",
    "iv",
    "of",
    "the",
    "to",
}


def _tokens(value: str) -> set[str]:
    value = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", value)
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = "".join(
        char for char in normalized if not unicodedata.combining(char)
    ).casefold()
    return set(re.findall(r"[a-z0-9]+", ascii_text)) - IGNORED_TOKENS


def _pdf_library_root() -> Path:
    root = Path(settings.shared_pdfs_directory).resolve()
    if not root.is_dir():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The shared PDF library is unavailable",
        )
    return root


def _pdf_files(root: Path) -> list[Path]:
    try:
        files = []
        for path in root.rglob("*"):
            if path.suffix.casefold() != ".pdf" or not path.is_file():
                continue
            resolved = path.resolve()
            if resolved.is_relative_to(root):
                files.append(resolved)
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to scan the shared PDF library",
        ) from exc
    return sorted(
        files,
        key=lambda path: path.relative_to(root).as_posix().casefold(),
    )


def _file_id(root: Path, path: Path) -> str:
    relative_path = path.relative_to(root).as_posix()
    return hashlib.sha256(relative_path.encode("utf-8")).hexdigest()[:32]


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as pdf_file:
            for chunk in iter(lambda: pdf_file.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to read a PDF in the shared library",
        ) from exc
    return digest.hexdigest()


def _sync_library(root: Path, db: Session) -> None:
    paths = _pdf_files(root)
    indexed_pdfs = db.query(LibraryPDF).options(selectinload(LibraryPDF.subjects)).all()
    pdf_by_path = {pdf.relative_path: pdf for pdf in indexed_pdfs}
    pdfs_by_hash: dict[str, list[LibraryPDF]] = {}
    for pdf in indexed_pdfs:
        if pdf.sha256:
            pdfs_by_hash.setdefault(pdf.sha256, []).append(pdf)

    entries_by_hash: dict[str, list[tuple[Path, int, datetime]]] = {}
    digest_by_path: dict[str, str] = {}
    for path in paths:
        relative_path = path.relative_to(root).as_posix()
        try:
            file_stat = path.stat()
        except OSError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to inspect a PDF in the shared library",
            ) from exc
        modified_at = datetime.fromtimestamp(file_stat.st_mtime, UTC)
        existing = pdf_by_path.get(relative_path)
        previous_modified_at = existing.modified_at if existing else None
        if previous_modified_at and previous_modified_at.tzinfo is None:
            previous_modified_at = previous_modified_at.replace(tzinfo=UTC)
        if (
            existing
            and existing.sha256
            and existing.size_bytes == file_stat.st_size
            and previous_modified_at == modified_at
        ):
            digest = existing.sha256
        else:
            digest = _file_sha256(path)
        digest_by_path[relative_path] = digest
        entries_by_hash.setdefault(digest, []).append(
            (path, file_stat.st_size, modified_at)
        )

    retained_ids: set[str] = set()
    for digest, entries in entries_by_hash.items():
        relative_paths = {path.relative_to(root).as_posix() for path, _, _ in entries}
        candidates = {
            pdf.id: pdf
            for relative_path in relative_paths
            if (pdf := pdf_by_path.get(relative_path)) is not None
        }
        candidates.update(
            {
                pdf.id: pdf
                for pdf in pdfs_by_hash.get(digest, [])
                if pdf.relative_path not in digest_by_path
                or digest_by_path[pdf.relative_path] == digest
            }
        )
        exact_hash_matches = [
            pdf for pdf in candidates.values() if pdf.sha256 == digest
        ]
        canonical = (
            min(
                exact_hash_matches,
                key=lambda pdf: (pdf.relative_path.casefold(), pdf.id),
            )
            if exact_hash_matches
            else min(
                candidates.values(),
                key=lambda pdf: (pdf.relative_path.casefold(), pdf.id),
                default=None,
            )
        )
        first_path, first_size, first_modified_at = entries[0]
        if canonical is None:
            canonical = LibraryPDF(
                id=_file_id(root, first_path),
                relative_path=first_path.relative_to(root).as_posix(),
                filename=first_path.name,
                size_bytes=first_size,
                modified_at=first_modified_at,
                sha256=digest,
            )
            db.add(canonical)
            db.flush()

        linked_subject_ids = {
            subject.id for pdf in candidates.values() for subject in pdf.subjects
        }
        duplicates = [pdf for pdf in candidates.values() if pdf.id != canonical.id]
        progress_by_user = {
            progress.user_id: progress
            for progress in db.query(PDFReadingProgress)
            .filter(PDFReadingProgress.library_pdf_id == canonical.id)
            .all()
        }
        for duplicate in duplicates:
            db.query(Note).filter(Note.library_pdf_id == duplicate.id).update(
                {Note.library_pdf_id: canonical.id}, synchronize_session=False
            )
            duplicate_progress = (
                db.query(PDFReadingProgress)
                .filter(PDFReadingProgress.library_pdf_id == duplicate.id)
                .all()
            )
            for progress in duplicate_progress:
                existing_progress = progress_by_user.get(progress.user_id)
                if existing_progress is None:
                    progress.library_pdf_id = canonical.id
                    progress_by_user[progress.user_id] = progress
                else:
                    if progress.updated_at > existing_progress.updated_at:
                        existing_progress.page_number = progress.page_number
                        existing_progress.updated_at = progress.updated_at
                    db.delete(progress)
            db.delete(duplicate)
        db.flush()

        canonical.relative_path = first_path.relative_to(root).as_posix()
        canonical.filename = first_path.name
        canonical.size_bytes = first_size
        canonical.modified_at = first_modified_at
        canonical.sha256 = digest
        canonical.subjects = (
            db.query(Subject).filter(Subject.id.in_(linked_subject_ids)).all()
            if linked_subject_ids
            else []
        )
        retained_ids.add(canonical.id)

    for pdf in indexed_pdfs:
        if pdf.id not in retained_ids:
            db.query(Note).filter(Note.library_pdf_id == pdf.id).update(
                {Note.library_pdf_id: None}, synchronize_session=False
            )
            db.query(PDFReadingProgress).filter(
                PDFReadingProgress.library_pdf_id == pdf.id
            ).delete(synchronize_session=False)
            db.delete(pdf)
    db.commit()


def _resolve_library_pdf(root: Path, pdf: LibraryPDF) -> Path:
    path = (root / pdf.relative_path).resolve()
    if (
        not path.is_relative_to(root)
        or not path.is_file()
        or path.suffix.casefold() != ".pdf"
    ):
        raise HTTPException(status_code=404, detail="PDF not found")
    return path


def _matched_subjects(file_tokens: set[str], subjects: list[Subject]) -> list[Subject]:
    matches = []
    for subject in subjects:
        name_tokens = _tokens(subject.name)
        code_tokens = _tokens(subject.code or "")
        if (name_tokens and name_tokens.issubset(file_tokens)) or (
            code_tokens and code_tokens.issubset(file_tokens)
        ):
            matches.append(subject)
    return matches


def _matched_fields(file_tokens: set[str]) -> list[str]:
    fields = set()
    for course in COURSES:
        course_tokens = _tokens(course.title)
        if course_tokens and course_tokens.issubset(file_tokens):
            fields.update(course.fields)
    return sorted(fields)


@router.get("/pdfs", response_model=list[LibraryPDFResponse])
async def list_library_pdfs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List the shared PDF files and match clear filename topics to subjects."""
    root = _pdf_library_root()
    _sync_library(root, db)
    subjects = (
        db.query(Subject)
        .filter(Subject.user_id == current_user.id)
        .order_by(Subject.name)
        .all()
    )
    pdfs = (
        db.query(LibraryPDF)
        .options(selectinload(LibraryPDF.subjects))
        .order_by(LibraryPDF.relative_path)
        .all()
    )
    results = []
    for pdf in pdfs:
        file_tokens = _tokens(pdf.relative_path)
        matched_subjects = _matched_subjects(file_tokens, subjects)
        results.append(
            LibraryPDFResponse(
                id=pdf.id,
                filename=pdf.filename,
                size_bytes=pdf.size_bytes,
                matched_subjects=[subject.name for subject in matched_subjects],
                matched_subject_ids=[subject.id for subject in matched_subjects],
                matched_fields=_matched_fields(file_tokens),
                linked_subject_ids=[
                    subject.id
                    for subject in pdf.subjects
                    if subject.user_id == current_user.id
                ],
            )
        )
    return results


@router.get(
    "/subjects/{subject_id}/pdfs",
    response_model=list[SubjectLibraryPDFResponse],
)
async def list_subject_library_pdfs(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject = get_user_subject_or_404(subject_id, current_user, db)
    root = _pdf_library_root()
    _sync_library(root, db)
    pdfs = (
        db.query(LibraryPDF)
        .options(selectinload(LibraryPDF.subjects))
        .order_by(LibraryPDF.filename)
        .all()
    )
    results = []
    for pdf in pdfs:
        linked = any(item.id == subject.id for item in pdf.subjects)
        suggested = subject in _matched_subjects(_tokens(pdf.relative_path), [subject])
        if linked or suggested:
            results.append(
                SubjectLibraryPDFResponse(
                    id=pdf.id,
                    filename=pdf.filename,
                    size_bytes=pdf.size_bytes,
                    linked=linked,
                    suggested=suggested and not linked,
                )
            )
    return results


@router.post("/link-matched")
async def link_all_matched_library_pdfs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Link every shared PDF to each owned subject its filename matches."""
    root = _pdf_library_root()
    _sync_library(root, db)
    subjects = (
        db.query(Subject)
        .filter(Subject.user_id == current_user.id)
        .order_by(Subject.name)
        .all()
    )
    pdfs = db.query(LibraryPDF).options(selectinload(LibraryPDF.subjects)).all()
    linked_count = 0
    for pdf in pdfs:
        _resolve_library_pdf(root, pdf)
        existing_subject_ids = {subject.id for subject in pdf.subjects}
        for subject in _matched_subjects(_tokens(pdf.relative_path), subjects):
            if subject.id not in existing_subject_ids:
                pdf.subjects.append(subject)
                existing_subject_ids.add(subject.id)
                linked_count += 1
    db.commit()
    return {"linked_count": linked_count}


@router.post(
    "/subjects/{subject_id}/pdfs/{pdf_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def link_library_pdf(
    subject_id: int,
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject = get_user_subject_or_404(subject_id, current_user, db)
    root = _pdf_library_root()
    _sync_library(root, db)
    pdf = db.get(LibraryPDF, pdf_id)
    if pdf is None:
        raise HTTPException(status_code=404, detail="PDF not found")
    _resolve_library_pdf(root, pdf)
    if all(existing.id != subject.id for existing in pdf.subjects):
        pdf.subjects.append(subject)
        db.commit()
    return None


@router.delete(
    "/subjects/{subject_id}/pdfs/{pdf_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unlink_library_pdf(
    subject_id: int,
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject = get_user_subject_or_404(subject_id, current_user, db)
    pdf = db.get(LibraryPDF, pdf_id)
    if pdf is None or all(existing.id != subject.id for existing in pdf.subjects):
        raise HTTPException(status_code=404, detail="PDF link not found")
    pdf.subjects.remove(subject)
    db.query(Note).filter(
        Note.library_pdf_id == pdf.id,
        Note.subject_id == subject.id,
    ).update({Note.library_pdf_id: None}, synchronize_session=False)
    db.commit()
    return None


@router.get("/pdfs/{pdf_id}")
async def read_library_pdf(
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve a shared PDF inline without exposing filesystem paths."""
    root = _pdf_library_root()
    _sync_library(root, db)
    pdf = db.get(LibraryPDF, pdf_id)
    if pdf is None:
        raise HTTPException(status_code=404, detail="PDF not found")
    path = _resolve_library_pdf(root, pdf)
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=path.name,
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


@router.get(
    "/pdfs/{pdf_id}/progress",
    response_model=PDFReadingProgressResponse,
)
async def get_library_pdf_progress(
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.get(LibraryPDF, pdf_id) is None:
        raise HTTPException(status_code=404, detail="PDF not found")
    progress = (
        db.query(PDFReadingProgress)
        .filter(
            PDFReadingProgress.user_id == current_user.id,
            PDFReadingProgress.library_pdf_id == pdf_id,
        )
        .first()
    )
    return {"page_number": progress.page_number if progress else 1}


@router.put(
    "/pdfs/{pdf_id}/progress",
    response_model=PDFReadingProgressResponse,
)
async def save_library_pdf_progress(
    pdf_id: str,
    progress_data: PDFReadingProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.get(LibraryPDF, pdf_id) is None:
        raise HTTPException(status_code=404, detail="PDF not found")
    progress = (
        db.query(PDFReadingProgress)
        .filter(
            PDFReadingProgress.user_id == current_user.id,
            PDFReadingProgress.library_pdf_id == pdf_id,
        )
        .first()
    )
    if progress is None:
        progress = PDFReadingProgress(
            user_id=current_user.id,
            library_pdf_id=pdf_id,
            page_number=progress_data.page_number,
        )
        db.add(progress)
    else:
        progress.page_number = progress_data.page_number
    db.commit()
    return {"page_number": progress.page_number}
