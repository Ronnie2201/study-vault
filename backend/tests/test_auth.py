import smtplib
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_application
from app.models import AuthSession, PasswordResetToken, User
from app.routers import auth as auth_router
from app.security import (
    create_password_reset_token,
    hash_password,
    hash_password_reset_token,
    hash_refresh_token,
    verify_password,
)

# Test database setup
TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture
def test_db():
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = testing_session_local()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def app(test_db):
    app = create_application()

    # Override dependency to use test database
    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    return app


@pytest.mark.asyncio
async def test_register_user(app):
    """Test that we can register a new user."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "password": "TestPass123",
                "full_name": "Test User",
                "fields_of_study": ["Mathematics", "Computer Science"],
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert "studyvault_refresh=" in response.headers["set-cookie"]
        assert data["user"]["email"] == "test@example.com"
        assert data["user"]["fields_of_study"] == [
            "Mathematics",
            "Computer Science",
        ]
        assert "hashed_password" not in data["user"]  # Never expose password hash


@pytest.mark.asyncio
async def test_login_user(app, test_db):
    """Test that we can login with correct credentials."""
    # Create a user directly in database
    user = User(
        email="login@example.com",
        hashed_password=hash_password("TestPass123"),
        full_name="Login Test",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "login@example.com",
                "password": "TestPass123",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "studyvault_refresh=" in response.headers["set-cookie"]


@pytest.mark.asyncio
async def test_refresh_session_issues_new_access_token(app, test_db):
    user = User(
        email="refresh@example.com",
        hashed_password=hash_password("TestPass123"),
        full_name="Refresh Test",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "refresh@example.com", "password": "TestPass123"},
        )
        assert login_response.status_code == 200

        refresh_response = await client.post("/api/v1/auth/refresh")

        assert refresh_response.status_code == 200
        renewed_token = refresh_response.json()["access_token"]
        assert renewed_token
        profile_response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {renewed_token}"},
        )
        assert profile_response.status_code == 200


@pytest.mark.asyncio
async def test_logout_revokes_refresh_session(app, test_db):
    user = User(
        email="logout@example.com",
        hashed_password=hash_password("TestPass123"),
        full_name="Logout Test",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/auth/login",
            data={"username": "logout@example.com", "password": "TestPass123"},
        )

        logout_response = await client.post("/api/v1/auth/logout")
        refresh_response = await client.post("/api/v1/auth/refresh")

    assert logout_response.status_code == 204
    assert refresh_response.status_code == 401


@pytest.mark.asyncio
async def test_login_wrong_password(app, test_db):
    """Test that login fails with wrong password."""
    user = User(
        email="wrong@example.com",
        hashed_password=hash_password("CorrectPass123"),
        full_name="Wrong Password Test",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "wrong@example.com",
                "password": "WrongPass123",
            },
        )

        assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user(app, test_db):
    """Test that we can get current user info with valid token."""
    # Create and login a user
    user = User(
        email="me@example.com",
        hashed_password=hash_password("TestPass123"),
        full_name="Me Test",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Login first
        login_response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "me@example.com",
                "password": "TestPass123",
            },
        )
        token = login_response.json()["access_token"]

        # Use token to get user info
        me_response = await client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
        )

        assert me_response.status_code == 200
        assert me_response.json()["email"] == "me@example.com"


@pytest.mark.asyncio
async def test_unauthorized_access(app):
    """Test that protected endpoint rejects missing token."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/auth/me")

        assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_current_user_profile(app, test_db):
    user = User(
        email="profile@example.com",
        hashed_password=hash_password("TestPass123"),
        full_name="Old Name",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "profile@example.com", "password": "TestPass123"},
        )
        token = login_response.json()["access_token"]
        response = await client.patch(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "full_name": "New Name",
                "fields_of_study": ["Mathematics", "Computer Science"],
                "study_level": "undergraduate",
                "study_year": 2,
                "institution": "Example University",
                "interests": ["AI", "software testing", "AI"],
            },
        )

    assert response.status_code == 200
    assert response.json()["full_name"] == "New Name"
    assert response.json()["fields_of_study"] == [
        "Mathematics",
        "Computer Science",
    ]
    assert response.json()["study_year"] == 2
    assert response.json()["institution"] == "Example University"
    assert response.json()["interests"] == ["AI", "software testing"]


def configure_test_smtp(monkeypatch):
    monkeypatch.setattr(auth_router.settings, "smtp_host", "smtp.example.test")
    monkeypatch.setattr(auth_router.settings, "smtp_username", "test-user")
    monkeypatch.setattr(auth_router.settings, "smtp_password", "test-password")
    monkeypatch.setattr(
        auth_router.settings, "smtp_from_email", "StudyVault <noreply@example.test>"
    )
    monkeypatch.setattr(auth_router.settings, "frontend_url", "https://studyvault.test")


@pytest.mark.asyncio
async def test_password_reset_request_is_non_enumerating_and_stores_only_hash(
    app, test_db, monkeypatch
):
    configure_test_smtp(monkeypatch)
    sent_emails = []
    monkeypatch.setattr(
        auth_router,
        "send_password_reset_email",
        lambda recipient, reset_url: sent_emails.append((recipient, reset_url)),
    )

    user = User(
        email="reset@example.com",
        hashed_password=hash_password("OriginalPass123"),
        full_name="Reset User",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        unknown_response = await client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "unknown@example.com"},
        )
        known_response = await client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "reset@example.com"},
        )

    assert unknown_response.status_code == known_response.status_code == 200
    assert unknown_response.json() == known_response.json()
    assert len(sent_emails) == 1
    assert sent_emails[0][0] == user.email
    token = parse_qs(urlparse(sent_emails[0][1]).query)["token"][0]
    stored_token = test_db.query(PasswordResetToken).one()
    assert stored_token.token_hash == hash_password_reset_token(token)
    assert stored_token.token_hash != token


@pytest.mark.asyncio
async def test_password_reset_consumes_token_and_revokes_refresh_sessions(
    app, test_db
):
    user = User(
        email="reset-session@example.com",
        hashed_password=hash_password("OriginalPass123"),
        full_name="Reset Session User",
    )
    test_db.add(user)
    test_db.flush()
    token, token_hash = create_password_reset_token()
    test_db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
    )
    test_db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_refresh_token("existing-refresh-token"),
            expires_at=datetime.now(UTC) + timedelta(days=10),
        )
    )
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": token, "new_password": "ChangedPass456"},
        )
        repeated_response = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": token, "new_password": "ChangedPass456"},
        )

    assert response.status_code == 200
    assert "studyvault_refresh=" in response.headers["set-cookie"]
    assert verify_password("ChangedPass456", user.hashed_password)
    assert test_db.query(AuthSession).filter_by(user_id=user.id).count() == 0
    assert test_db.query(PasswordResetToken).filter_by(user_id=user.id).count() == 0
    assert repeated_response.status_code == 400


@pytest.mark.asyncio
async def test_password_reset_rejects_expired_token(app, test_db):
    user = User(
        email="expired-reset@example.com",
        hashed_password=hash_password("OriginalPass123"),
        full_name="Expired Reset User",
    )
    test_db.add(user)
    test_db.flush()
    token, token_hash = create_password_reset_token()
    test_db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": token, "new_password": "ChangedPass456"},
        )

    assert response.status_code == 400
    assert verify_password("OriginalPass123", user.hashed_password)
    assert test_db.query(PasswordResetToken).filter_by(user_id=user.id).count() == 0


@pytest.mark.asyncio
async def test_password_reset_request_removes_token_when_email_delivery_fails(
    app, test_db, monkeypatch
):
    configure_test_smtp(monkeypatch)
    user = User(
        email="delivery-failure@example.com",
        hashed_password=hash_password("OriginalPass123"),
        full_name="Delivery Failure User",
    )
    test_db.add(user)
    test_db.commit()

    def fail_delivery(recipient, reset_url):
        raise smtplib.SMTPException("test delivery failure")

    monkeypatch.setattr(auth_router, "send_password_reset_email", fail_delivery)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": user.email},
        )

    assert response.status_code == 200
    assert test_db.query(PasswordResetToken).filter_by(user_id=user.id).count() == 0


@pytest.mark.asyncio
async def test_update_current_user_rejects_null_name(app, test_db):
    user = User(
        email="null-profile@example.com",
        hashed_password=hash_password("TestPass123"),
        full_name="Old Name",
    )
    test_db.add(user)
    test_db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "null-profile@example.com", "password": "TestPass123"},
        )
        token = login_response.json()["access_token"]
        response = await client.patch(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
            json={"full_name": None},
        )

    assert response.status_code == 422
