from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from app.models.note import Note
    from app.models.subject import Subject


library_pdf_subjects = Table(
    "library_pdf_subjects",
    Base.metadata,
    Column(
        "library_pdf_id",
        ForeignKey("library_pdfs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "subject_id",
        ForeignKey("subjects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class LibraryPDF(Base):
    __tablename__ = "library_pdfs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    relative_path: Mapped[str] = mapped_column(
        String(1024), unique=True, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    modified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)

    subjects: Mapped[list[Subject]] = relationship(
        secondary=library_pdf_subjects, back_populates="library_pdfs"
    )
    notes: Mapped[list[Note]] = relationship(back_populates="library_pdf")
