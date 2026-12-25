from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.course_catalog import STUDY_FIELDS
from app.models.deadline import DeadlineType

# ============ AUTHENTICATION SCHEMAS ============

StudyLevel = Literal["undergraduate", "graduate"]


def validate_study_fields(value: list[str] | None) -> list[str] | None:
    if value is None:
        raise ValueError("Study fields cannot be null")
    if len(set(value)) != len(value):
        raise ValueError("Study fields must be unique")
    invalid_fields = sorted(set(value) - set(STUDY_FIELDS))
    if invalid_fields:
        raise ValueError(f"Unknown fields of study: {', '.join(invalid_fields)}")
    return value


def normalize_interests(value: list[str] | None) -> list[str]:
    if value is None:
        raise ValueError("Interests cannot be null")
    normalized: list[str] = []
    seen: set[str] = set()
    for interest in value:
        item = interest.strip()
        normalized_item = item.casefold()
        if item and normalized_item not in seen:
            normalized.append(item)
            seen.add(normalized_item)
    return normalized


def _validate_password_strength(value: str) -> str:
    if not any(char.isdigit() for char in value):
        raise ValueError("Password must contain at least one digit")
    if not any(char.isupper() for char in value):
        raise ValueError("Password must contain at least one uppercase letter")
    return value


class UserCreate(BaseModel):
    """Schema for user registration."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=100)
    fields_of_study: list[str] = Field(min_length=1, max_length=5)
    study_level: StudyLevel | None = None
    study_year: int | None = Field(None, ge=1, le=8)
    institution: str | None = Field(None, max_length=150)
    interests: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        return _validate_password_strength(v)

    @field_validator("fields_of_study")
    @classmethod
    def validate_fields_of_study(cls, value: list[str]) -> list[str]:
        return validate_study_fields(value) or []

    @field_validator("interests")
    @classmethod
    def validate_interests(cls, value: list[str]) -> list[str]:
        return normalize_interests(value)

    @field_validator("institution")
    @classmethod
    def normalize_institution(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class MessageResponse(BaseModel):
    message: str


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    fields_of_study: list[str]
    study_level: StudyLevel | None
    study_year: int | None
    institution: str | None
    interests: list[str]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=100)
    fields_of_study: list[str] | None = Field(None, min_length=1, max_length=5)
    study_level: StudyLevel | None = None
    study_year: int | None = Field(None, ge=1, le=8)
    institution: str | None = Field(None, max_length=150)
    interests: list[str] | None = Field(None, max_length=10)

    @field_validator("full_name")
    @classmethod
    def full_name_cannot_be_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Full name cannot be null")
        return value

    @field_validator("fields_of_study")
    @classmethod
    def validate_fields_of_study(cls, value: list[str] | None) -> list[str] | None:
        return validate_study_fields(value)

    @field_validator("interests")
    @classmethod
    def validate_interests(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            raise ValueError("Interests cannot be null")
        return normalize_interests(value)

    @field_validator("institution")
    @classmethod
    def normalize_institution(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class CourseRecommendationResponse(BaseModel):
    slug: str
    title: str
    description: str
    fields: list[str]
    tags: list[str]
    study_level: StudyLevel
    suggested_year: int
    matched_fields: list[str]
    matched_interests: list[str]
    already_added: bool


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenData(BaseModel):
    user_id: int | None = None
    email: str | None = None


# ============ SUBJECT SCHEMAS ============


class SubjectBase(BaseModel):
    """Shared fields for subject creation and updates."""

    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(None, max_length=50)
    color: str = Field(default="#3B82F6", pattern="^#[0-9A-Fa-f]{6}$")


class SubjectCreate(SubjectBase):
    """Schema for creating a subject."""

    pass


class SubjectUpdate(BaseModel):
    """Schema for updating a subject. All fields optional (partial update)."""

    name: str | None = Field(None, min_length=1, max_length=200)
    code: str | None = Field(None, max_length=50)
    color: str | None = Field(None, pattern="^#[0-9A-Fa-f]{6}$")


class SubjectResponse(SubjectBase):
    """Schema for subject data returned to client."""

    id: int
    user_id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ============ NOTE SCHEMAS ============


class NoteBase(BaseModel):
    """Shared fields for note creation and updates."""

    title: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=100_000)  # 100KB limit


class NoteCreate(NoteBase):
    """Schema for creating a note."""

    library_pdf_id: str | None = None
    personal_pdf_id: int | None = None
    page_number: int | None = Field(None, ge=1, le=100_000)

    @field_validator("library_pdf_id", "personal_pdf_id")
    @classmethod
    def note_source_must_be_positive_or_null(
        cls, value: str | int | None
    ) -> str | int | None:
        if isinstance(value, str) and not value.strip():
            raise ValueError("PDF source ID cannot be empty")
        if isinstance(value, int) and value < 1:
            raise ValueError("PDF source ID must be positive")
        return value

    @model_validator(mode="after")
    def note_source_must_be_unique(self):
        if self.library_pdf_id and self.personal_pdf_id:
            raise ValueError("A note can be linked to only one PDF")
        return self


class NoteUpdate(BaseModel):
    """Schema for updating a note."""

    title: str | None = Field(None, min_length=1, max_length=200)
    content: str | None = Field(None, max_length=100_000)


class NoteResponse(NoteBase):
    """Schema for note data returned to client."""

    id: int
    subject_id: int
    library_pdf_id: str | None
    personal_pdf_id: int | None
    page_number: int | None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ============ DEADLINE SCHEMAS ============

# from app.models.deadline import DeadlineType


class DeadlineBase(BaseModel):
    """Shared fields for deadline creation."""

    title: str = Field(min_length=1, max_length=200)
    due_date: datetime
    type: DeadlineType = DeadlineType.OTHER


class DeadlineCreate(DeadlineBase):
    """Schema for creating a deadline."""

    pass


class DeadlineUpdate(BaseModel):
    """Schema for updating a deadline."""

    title: str | None = Field(None, min_length=1, max_length=200)
    due_date: datetime | None = None
    type: DeadlineType | None = None
    is_completed: bool | None = None


class DeadlineResponse(DeadlineBase):
    """Schema for deadline data returned to client."""

    id: int
    subject_id: int
    is_completed: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DeadlineSummary(BaseModel):
    id: int
    title: str
    due_date: datetime
    type: DeadlineType
    subject_id: int
    subject_name: str


class DashboardResponse(BaseModel):
    subject_count: int
    note_count: int
    upcoming_deadline_count: int
    upcoming_deadlines: list[DeadlineSummary]


class NoteSearchResult(BaseModel):
    id: int
    subject_id: int
    title: str
    content: str
    created_at: datetime
    updated_at: datetime
    subject_name: str

    model_config = ConfigDict(from_attributes=True)


class AttachmentResponse(BaseModel):
    id: int
    subject_id: int
    filename: str
    content_type: str
    size_bytes: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class AttachmentPreviewSection(BaseModel):
    heading: str
    content: str


class AttachmentTextPreview(BaseModel):
    filename: str
    sections: list[AttachmentPreviewSection]


class LibraryPDFResponse(BaseModel):
    id: str
    filename: str
    size_bytes: int
    matched_subjects: list[str]
    matched_subject_ids: list[int]
    matched_fields: list[str]
    linked_subject_ids: list[int]


class SubjectLibraryPDFResponse(BaseModel):
    id: str
    filename: str
    size_bytes: int
    linked: bool
    suggested: bool


class PersonalPDFResponse(BaseModel):
    id: int
    filename: str
    size_bytes: int
    subject_id: int | None
    suggested_subject_id: int | None
    classification_confidence: float | None
    classification_reason: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class PDFReadingProgressUpdate(BaseModel):
    page_number: int = Field(ge=1, le=100_000)


class PDFReadingProgressResponse(BaseModel):
    page_number: int


# ============ PAGINATION ============


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper."""

    items: list
    total: int
    page: int
    page_size: int
    total_pages: int
