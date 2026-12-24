from datetime import UTC, datetime, timedelta

import pytest


@pytest.mark.asyncio
async def test_dashboard_returns_user_counts_and_upcoming_deadlines(client):
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Calculus", "color": "#3B82F6"},
    )
    subject_id = subject.json()["id"]
    await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Limits", "content": "Continuity"},
    )
    await client.post(
        f"/api/v1/subjects/{subject_id}/deadlines",
        json={
            "title": "Exam",
            "due_date": (datetime.now(UTC) + timedelta(days=5)).isoformat(),
            "type": "exam",
        },
    )

    response = await client.get("/api/v1/dashboard/summary")

    assert response.status_code == 200
    assert response.json()["subject_count"] == 1
    assert response.json()["note_count"] == 1
    assert response.json()["upcoming_deadline_count"] == 1
    assert response.json()["upcoming_deadlines"][0]["subject_name"] == "Calculus"


@pytest.mark.asyncio
async def test_note_search_finds_title_and_content(client):
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Physics", "color": "#3B82F6"},
    )
    subject_id = subject.json()["id"]
    await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Lecture", "content": "Quantum mechanics"},
    )

    response = await client.get(
        "/api/v1/search/notes", params={"q": "quantum"}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["title"] == "Lecture"
    assert data["items"][0]["subject_name"] == "Physics"


@pytest.mark.asyncio
async def test_note_search_is_scoped_to_current_user(client, test_db, other_user):
    from app.models import Note, Subject

    private_subject = Subject(user_id=other_user.id, name="Private", color="#3B82F6")
    test_db.add(private_subject)
    test_db.flush()
    test_db.add(
        Note(
            subject_id=private_subject.id,
            title="Secret",
            content="distinctive search phrase",
        )
    )
    test_db.commit()

    response = await client.get(
        "/api/v1/search/notes", params={"q": "distinctive"}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0
