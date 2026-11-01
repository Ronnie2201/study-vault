from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.deadline import DeadlineType

# ============ AUTHENTICATION SCHEMAS ============


class UserCreate(BaseModel):
    """Schema for user registration."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=100)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not any(char.isdigit() for char in v):
            raise ValueError("Password must contain at least one digit")
        if not any(char.isupper() for char in v):
            raise ValueError("Password must contain at least one uppercase letter")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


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

    pass


class NoteUpdate(BaseModel):
    """Schema for updating a note."""

    title: str | None = Field(None, min_length=1, max_length=200)
    content: str | None = Field(None, max_length=100_000)


class NoteResponse(NoteBase):
    """Schema for note data returned to client."""

    id: int
    subject_id: int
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


# ============ PAGINATION ============


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper."""

    items: list
    total: int
    page: int
    page_size: int
    total_pages: int
