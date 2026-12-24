from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy.orm import Session

from .models import Note, Subject, User

MAX_CLASSIFICATION_PAGES = 2
MAX_CLASSIFICATION_CHARACTERS = 40_000
AUTO_ASSIGN_CONFIDENCE = 0.9
STOP_WORDS = {"a", "an", "and", "for", "in", "of", "the", "to"}


@dataclass(frozen=True)
class PDFSubjectMatch:
    subject: Subject | None
    confidence: float | None
    reason: str


def normalize_text(value: str) -> str:
    value = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", value)
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = "".join(
        char for char in normalized if not unicodedata.combining(char)
    ).casefold()
    return " ".join(re.findall(r"[a-z0-9]+", ascii_text))


def _tokens(value: str) -> set[str]:
    return set(normalize_text(value).split()) - STOP_WORDS


def _matches_phrase(haystack: str, phrase: str) -> bool:
    return bool(phrase) and f" {phrase} " in f" {haystack} "


def _extract_first_pages(content: bytes) -> tuple[str, str]:
    try:
        reader = PdfReader(BytesIO(content), strict=False)
        if reader.is_encrypted:
            return "", "encrypted_pdf"
        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages[:MAX_CLASSIFICATION_PAGES]
        )
    except (PdfReadError, EOFError, ValueError):
        return "", "text_extraction_failed"
    if not text.strip():
        return "", "no_extractable_text"
    return text[:MAX_CLASSIFICATION_CHARACTERS], "text_extracted"


def classify_personal_pdf(
    filename: str,
    content: bytes,
    user: User,
    db: Session,
) -> PDFSubjectMatch:
    subjects = (
        db.query(Subject).filter(Subject.user_id == user.id).order_by(Subject.id).all()
    )
    if not subjects:
        return PDFSubjectMatch(None, None, "no_subjects")

    filename_text = normalize_text(filename.rsplit(".", 1)[0])
    filename_compact = filename_text.replace(" ", "")
    direct_matches = []
    for subject in subjects:
        name = normalize_text(subject.name)
        code = normalize_text(subject.code or "")
        compact_code = code.replace(" ", "")
        if code and (
            _matches_phrase(filename_text, code)
            or (len(compact_code) >= 4 and compact_code in filename_compact)
        ):
            direct_matches.append((subject, 1.0, "filename_course_code_match"))
        elif name and _matches_phrase(filename_text, name):
            direct_matches.append((subject, 0.98, "filename_subject_match"))

    if len(direct_matches) == 1:
        subject, confidence, reason = direct_matches[0]
        return PDFSubjectMatch(subject, confidence, reason)
    if len(direct_matches) > 1:
        subject, _, _ = direct_matches[0]
        return PDFSubjectMatch(subject, 0.75, "ambiguous_filename_match")

    text, extraction_status = _extract_first_pages(content)
    if not text:
        return PDFSubjectMatch(None, None, extraction_status)

    normalized_text = normalize_text(text)
    text_tokens = _tokens(text)
    candidates = []
    for subject in subjects:
        name = normalize_text(subject.name)
        code = normalize_text(subject.code or "")
        compact_code = code.replace(" ", "")
        if code and (
            _matches_phrase(normalized_text, code)
            or (
                len(compact_code) >= 4
                and compact_code in normalized_text.replace(" ", "")
            )
        ):
            candidates.append((subject, 0.96, "text_course_code_match"))
            continue
        if name and len(_tokens(name)) >= 2 and _matches_phrase(normalized_text, name):
            candidates.append((subject, 0.93, "text_subject_match"))
            continue

        note_titles = [
            title
            for (title,) in db.query(Note.title)
            .filter(Note.subject_id == subject.id)
            .all()
        ]
        subject_terms = _tokens(f"{subject.name} {subject.code or ''}")
        note_terms = _tokens(" ".join(note_titles))
        signal_terms = subject_terms | note_terms
        overlap = signal_terms & text_tokens
        if len(overlap) >= 2 and signal_terms:
            confidence = min(0.84, 0.5 + 0.34 * len(overlap) / len(signal_terms))
            candidates.append((subject, confidence, "text_keyword_match"))

    if not candidates:
        return PDFSubjectMatch(None, None, "no_subject_match")

    candidates.sort(key=lambda candidate: (-candidate[1], candidate[0].id))
    subject, confidence, reason = candidates[0]
    if len(candidates) > 1 and confidence - candidates[1][1] < 0.08:
        return PDFSubjectMatch(subject, min(confidence, 0.84), "ambiguous_text_match")
    return PDFSubjectMatch(subject, confidence, reason)
