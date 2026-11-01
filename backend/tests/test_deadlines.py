from datetime import UTC, datetime, timedelta

import pytest


def future_date(days: int = 7) -> str:
    """Helper: return ISO date string N days in the future."""
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


@pytest.mark.asyncio
async def test_create_deadline(client):
    """Test creating a deadline."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Math", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    response = await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={
            "title": "Midterm Exam",
            "due_date": future_date(14),
            "type": "exam",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Midterm Exam"
    assert data["type"] == "exam"
    assert data["is_completed"] is False


@pytest.mark.asyncio
async def test_list_deadlines_ordered_by_due_date(client):
    """Test that deadlines come back sorted by due date (soonest first)."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Math", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    # Create deadlines out of order
    await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={"title": "Far", "due_date": future_date(30), "type": "exam"},
    )
    await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={"title": "Near", "due_date": future_date(3), "type": "assignment"},
    )
    await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={"title": "Middle", "due_date": future_date(10), "type": "project"},
    )

    response = await client.get(f"/api/v1/subjects/{subject_id}/deadlines")
    data = response.json()
    titles = [item["title"] for item in data["items"]]
    assert titles == ["Near", "Middle", "Far"]


@pytest.mark.asyncio
async def test_mark_deadline_completed(client):
    """Test marking a deadline as completed."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Math", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    deadline_response = await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={
            "title": "Assignment 1",
            "due_date": future_date(5),
            "type": "assignment",
        },
    )
    deadline_id = deadline_response.json()["id"]

    # Mark as completed
    response = await client.patch(
        f"/api/v1/deadlines/{deadline_id}",
        json={"is_completed": True},
    )
    assert response.status_code == 200
    assert response.json()["is_completed"] is True


@pytest.mark.asyncio
async def test_delete_deadline(client):
    """Test deleting a deadline."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Math", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    deadline_response = await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={"title": "Delete Me", "due_date": future_date(1), "type": "other"},
    )
    deadline_id = deadline_response.json()["id"]

    response = await client.delete(f"/api/v1/deadlines/{deadline_id}")
    assert response.status_code == 204

    get_response = await client.get(f"/api/v1/deadlines/{deadline_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_invalid_deadline_type(client):
    """Test that invalid deadline types are rejected."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Math", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    response = await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={
            "title": "Invalid",
            "due_date": future_date(5),
            "type": "not_a_valid_type",
        },
    )
    assert response.status_code == 422
