from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables"""

    # Database
    database_url: str = "postgresql://studyuser:studypass@localhost:5432/studyvault"

    # App
    app_name: str = "StudyVault API"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000"

    # Security
    secret_key: str = "dev-only-change-me"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30
    refresh_cookie_secure: bool = False
    uploads_directory: str = "uploads"
    shared_pdfs_directory: str = str(
        Path(__file__).resolve().parents[2] / "ALLSUBJECTS"
    )
    max_upload_size_bytes: int = 20 * 1024 * 1024
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = 0.1
    s3_bucket_name: str | None = Field(
        default=None,
        validation_alias=AliasChoices("S3_BUCKET_NAME", "S3_BUCKET", "s3_bucket_name"),
    )
    s3_endpoint_url: str | None = None
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    aws_region: str = "auto"
    frontend_url: str = "http://localhost:3000"
    password_reset_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
