from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from app.models.library_pdf import LibraryPDF
    from app.models.personal_pdf import PersonalPDF
    from app.models.subject import Subject


class Note(Base):
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    library_pdf_id: Mapped[str | None] = mapped_column(
        ForeignKey("library_pdfs.id", ondelete="SET NULL"), index=True
    )
    personal_pdf_id: Mapped[int | None] = mapped_column(
        ForeignKey("personal_pdfs.id", ondelete="SET NULL"), index=True
    )
    page_number: Mapped[int | None] = mapped_column()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    subject: Mapped[Subject] = relationship(back_populates="notes")
    library_pdf: Mapped[LibraryPDF | None] = relationship(back_populates="notes")
    personal_pdf: Mapped[PersonalPDF | None] = relationship(back_populates="notes")
