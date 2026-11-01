import pytest

from app.deps import get_current_user


@pytest.mark.asyncio
async def test_user_cannot_access_other_users_subject(app, test_db, other_user, client):
    """Test that user A cannot see user B's subject."""
    # Create a subject as the test user (owner)
    create_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Owner's Subject", "color": "#3B82F6"},
    )
    subject_id = create_response.json()["id"]

    # Now switch to the other user
    app.dependency_overrides[get_current_user] = lambda: other_user

    # Other user tries to access the subject
    response = await client.get(f"/api/v1/subjects/{subject_id}")
    assert response.status_code == 404  # Not 403! We don't leak existence.

    # Other user tries to update it
    response = await client.patch(
        f"/api/v1/subjects/{subject_id}",
        json={"name": "Hacked"},
    )
    assert response.status_code == 404

    # Other user tries to delete it
    response = await client.delete(f"/api/v1/subjects/{subject_id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_other_users_subjects_not_in_list(app, test_db, other_user, client):
    """Test that listing only shows the current user's subjects."""
    # Create subject as test user
    await client.post(
        "/api/v1/subjects/",
        json={"name": "Mine", "color": "#3B82F6"},
    )

    # Switch to other user
    app.dependency_overrides[get_current_user] = lambda: other_user

    # List should be empty
    response = await client.get("/api/v1/subjects/")
    data = response.json()
    assert data["total"] == 0
