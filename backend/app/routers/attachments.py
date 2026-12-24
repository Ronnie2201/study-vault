import re
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Attachment, Subject, User
from ..schemas import (
    AttachmentPreviewSection,
    AttachmentResponse,
    AttachmentTextPreview,
)
from ..storage import delete_upload, load_upload, save_upload
from .subjects import get_user_subject_or_404

router = APIRouter(tags=["attachments"])

ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    ),
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
MAX_PREVIEW_ARCHIVE_ENTRIES = 2_000
MAX_PREVIEW_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_PREVIEW_TEXT_CHARACTERS = 500_000


def get_user_attachment_or_404(
    attachment_id: int, user: User, db: Session
) -> Attachment:
    attachment = (
        db.query(Attachment)
        .join(Subject, Attachment.subject_id == Subject.id)
        .filter(Attachment.id == attachment_id, Subject.user_id == user.id)
        .first()
    )
    if attachment is None:
        raise HTTPException(status_code=404, detail="Attachment not found")
    return attachment


def _check_preview_archive(archive: ZipFile) -> None:
    entries = archive.infolist()
    if (
        len(entries) > MAX_PREVIEW_ARCHIVE_ENTRIES
        or sum(entry.file_size for entry in entries)
        > MAX_PREVIEW_UNCOMPRESSED_BYTES
    ):
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Document is too large to preview",
        )


def _docx_preview(archive: ZipFile) -> list[AttachmentPreviewSection]:
    document = SafeET.fromstring(archive.read("word/document.xml"))
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for paragraph in document.findall(".//w:p", namespace):
        text = "".join(
            node.text or "" for node in paragraph.findall(".//w:t", namespace)
        )
        if text.strip():
            paragraphs.append(text)
    return [
        AttachmentPreviewSection(
            heading="Document",
            content="\n\n".join(paragraphs)
            or "No extractable text was found in this document.",
        )
    ]


def _pptx_preview(archive: ZipFile) -> list[AttachmentPreviewSection]:
    slides = []
    for name in archive.namelist():
        match = re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name)
        if match:
            slides.append((int(match.group(1)), name))

    namespace = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    sections = []
    for slide_number, name in sorted(slides):
        slide = SafeET.fromstring(archive.read(name))
        paragraphs = []
        for paragraph in slide.findall(".//a:p", namespace):
            text = "".join(
                node.text or "" for node in paragraph.findall(".//a:t", namespace)
            )
            if text.strip():
                paragraphs.append(text)
        sections.append(
            AttachmentPreviewSection(
                heading=f"Slide {slide_number}",
                content="\n".join(paragraphs)
                or "No extractable text was found on this slide.",
            )
        )
    if not sections:
        sections.append(
            AttachmentPreviewSection(
                heading="Presentation",
                content="No slides were found in this presentation.",
            )
        )
    return sections


def _office_document_preview(
    attachment: Attachment, content: bytes
) -> AttachmentTextPreview:
    try:
        with ZipFile(BytesIO(content)) as archive:
            _check_preview_archive(archive)
            if Path(attachment.filename).suffix.lower() == ".docx":
                sections = _docx_preview(archive)
            else:
                sections = _pptx_preview(archive)
    except HTTPException:
        raise
    except (
        BadZipFile,
        KeyError,
        ParseError,
        DefusedXmlException,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to preview this document; download the original instead",
        ) from exc
    if sum(len(section.content) for section in sections) > MAX_PREVIEW_TEXT_CHARACTERS:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Extracted document text is too large to preview",
        )
    return AttachmentTextPreview(filename=attachment.filename, sections=sections)


@router.get(
    "/subjects/{subject_id}/attachments",
    response_model=list[AttachmentResponse],
)
async def list_attachments(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject = get_user_subject_or_404(subject_id, current_user, db)
    return (
        db.query(Attachment)
        .filter(Attachment.subject_id == subject.id)
        .order_by(Attachment.created_at.desc())
        .all()
    )


@router.post(
    "/subjects/{subject_id}/attachments",
    response_model=AttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    subject_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject = get_user_subject_or_404(subject_id, current_user, db)
    filename = Path((file.filename or "").replace("\\", "/")).name
    extension = Path(filename).suffix.lower()
    expected_type = ALLOWED_TYPES.get(extension)
    if not filename or expected_type is None or file.content_type != expected_type:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type",
        )

    content = await file.read(settings.max_upload_size_bytes + 1)
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the maximum upload size",
        )
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="File cannot be empty",
        )

    storage_key = f"{uuid4().hex}{extension}"
    save_upload(storage_key, content)

    attachment = Attachment(
        subject_id=subject.id,
        filename=filename,
        storage_key=storage_key,
        content_type=expected_type,
        size_bytes=len(content),
    )
    db.add(attachment)
    try:
        db.commit()
        db.refresh(attachment)
    except Exception:
        delete_upload(storage_key)
        raise
    return attachment


@router.get("/attachments/{attachment_id}/download")
async def download_attachment(
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attachment = get_user_attachment_or_404(attachment_id, current_user, db)
    try:
        content = load_upload(attachment.storage_key)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404, detail="Attachment file not found"
        ) from exc
    return Response(
        content=content,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename*=UTF-8''{quote(attachment.filename)}"
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/attachments/{attachment_id}/preview",
    response_model=AttachmentTextPreview,
)
async def preview_attachment(
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attachment = get_user_attachment_or_404(attachment_id, current_user, db)
    try:
        content = load_upload(attachment.storage_key)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404, detail="Attachment file not found"
        ) from exc

    extension = Path(attachment.filename).suffix.lower()
    if extension in {".pdf", ".png", ".jpg", ".jpeg", ".webp"}:
        return Response(
            content=content,
            media_type=attachment.content_type,
            headers={
                "Content-Disposition": (
                    f"inline; filename*=UTF-8''{quote(attachment.filename)}"
                ),
                "X-Content-Type-Options": "nosniff",
            },
        )
    return _office_document_preview(attachment, content)


@router.delete(
    "/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_attachment(
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attachment = get_user_attachment_or_404(attachment_id, current_user, db)
    db.delete(attachment)
    db.commit()
    delete_upload(attachment.storage_key)
