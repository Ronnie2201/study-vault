from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from app.models.personal_pdf import PersonalPDF
    from app.models.subject import Subject


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    fields_of_study: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    study_level: Mapped[str | None] = mapped_column(String(20))
    study_year: Mapped[int | None] = mapped_column(Integer)
    institution: Mapped[str | None] = mapped_column(String(150))
    interests: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    # Relationships
    subjects: Mapped[list[Subject]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",  # Efficient loading strategy
    )
    personal_pdfs: Mapped[list[PersonalPDF]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
