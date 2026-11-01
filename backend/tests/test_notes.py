import pytest


@pytest.mark.asyncio
async def test_create_and_list_notes(client):
    """Test creating and listing notes."""
    # Create a subject first
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Math", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    # Create two notes
    await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Note 1", "content": "Content 1"},
    )
    await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Note 2", "content": "Content 2"},
    )

    # List notes
    response = await client.get(f"/api/v1/subjects/{subject_id}/notes")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2


@pytest.mark.asyncio
async def test_update_note_updates_timestamp(client):
    """Test that updating a note changes updated_at."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Test", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    note_response = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Original", "content": "Original content"},
    )
    note = note_response.json()
    original_updated = note["updated_at"]

    import asyncio

    await asyncio.sleep(1)  # Ensure timestamp differs

    update_response = await client.patch(
        f"/api/v1/notes/{note['id']}",
        json={"title": "Updated"},
    )
    assert update_response.status_code == 200
    updated = update_response.json()
    assert updated["title"] == "Updated"
    assert updated["updated_at"] != original_updated


@pytest.mark.asyncio
async def test_delete_note(client):
    """Test deleting a note."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Test", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    note_response = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Delete Me", "content": "Temporary"},
    )
    note_id = note_response.json()["id"]

    delete_response = await client.delete(f"/api/v1/notes/{note_id}")
    assert delete_response.status_code == 204

    # Verify it's gone
    get_response = await client.get(f"/api/v1/notes/{note_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_create_note_validation(client):
    """Test that note validation works."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Test", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    # Empty title should fail
    response = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "", "content": "Valid content"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_cascade_delete_notes_with_subject(client):
    """Test that deleting a subject also deletes its notes."""
    subject_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Cascade Test", "color": "#3B82F6"},
    )
    subject_id = subject_response.json()["id"]

    note_response = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Will be deleted", "content": "..."},
    )
    note_id = note_response.json()["id"]

    # Delete the subject
    await client.delete(f"/api/v1/subjects/{subject_id}")

    # Note should be gone too
    get_response = await client.get(f"/api/v1/notes/{note_id}")
    assert get_response.status_code == 404
