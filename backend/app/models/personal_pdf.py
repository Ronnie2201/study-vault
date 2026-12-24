from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from app.models.note import Note
    from app.models.subject import Subject
    from app.models.user import User


class PersonalPDF(Base):
    __tablename__ = "personal_pdfs"
    __table_args__ = (
        UniqueConstraint("user_id", "sha256", name="uq_personal_pdf_user_sha256"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="SET NULL"), index=True
    )
    suggested_subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="SET NULL")
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    classification_confidence: Mapped[float | None] = mapped_column(Float)
    classification_reason: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    user: Mapped[User] = relationship(back_populates="personal_pdfs")
    subject: Mapped[Subject | None] = relationship(
        foreign_keys=[subject_id], back_populates="personal_pdfs"
    )
    suggested_subject: Mapped[Subject | None] = relationship(
        foreign_keys=[suggested_subject_id]
    )
    notes: Mapped[list[Note]] = relationship(back_populates="personal_pdf")
