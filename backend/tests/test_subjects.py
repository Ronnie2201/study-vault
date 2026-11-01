import pytest


@pytest.mark.asyncio
async def test_create_subject(client):
    """Test creating a subject."""
    response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Calculus II", "code": "SMA 210", "color": "#3B82F6"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Calculus II"
    assert data["code"] == "SMA 210"
    assert data["color"] == "#3B82F6"
    assert "id" in data
    assert "user_id" in data


@pytest.mark.asyncio
async def test_list_subjects_empty(client):
    """Test listing when there are no subjects."""
    response = await client.get("/api/v1/subjects/")
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["total"] == 0
    assert data["page"] == 1
    assert data["total_pages"] == 0


@pytest.mark.asyncio
async def test_list_subjects_with_pagination(client):
    """Test that pagination works correctly."""
    # Create 5 subjects
    for i in range(5):
        await client.post(
            "/api/v1/subjects/",
            json={"name": f"Subject {i}", "color": "#3B82F6"},
        )

    # Request page 1 with page_size=2
    response = await client.get("/api/v1/subjects/?page=1&page_size=2")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    assert data["total"] == 5
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["total_pages"] == 3

    # Request page 2
    response = await client.get("/api/v1/subjects/?page=2&page_size=2")
    data = response.json()
    assert len(data["items"]) == 2
    assert data["page"] == 2


@pytest.mark.asyncio
async def test_get_subject(client):
    """Test getting a single subject."""
    create_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Physics", "color": "#10B981"},
    )
    subject_id = create_response.json()["id"]

    response = await client.get(f"/api/v1/subjects/{subject_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Physics"


@pytest.mark.asyncio
async def test_get_subject_not_found(client):
    """Test 404 for nonexistent subject."""
    response = await client.get("/api/v1/subjects/99999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_subject_partial(client):
    """Test PATCH with partial update."""
    create_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Original", "code": "ABC 101", "color": "#3B82F6"},
    )
    subject_id = create_response.json()["id"]

    # Update only the name
    response = await client.patch(
        f"/api/v1/subjects/{subject_id}",
        json={"name": "Updated"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated"
    assert data["code"] == "ABC 101"  # Unchanged
    assert data["color"] == "#3B82F6"  # Unchanged


@pytest.mark.asyncio
async def test_delete_subject(client):
    """Test deleting a subject."""
    create_response = await client.post(
        "/api/v1/subjects/",
        json={"name": "To Delete", "color": "#EF4444"},
    )
    subject_id = create_response.json()["id"]

    response = await client.delete(f"/api/v1/subjects/{subject_id}")
    assert response.status_code == 204

    # Verify it's gone
    get_response = await client.get(f"/api/v1/subjects/{subject_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_create_subject_validation(client):
    """Test that invalid input is rejected."""
    # Empty name
    response = await client.post(
        "/api/v1/subjects/",
        json={"name": "", "color": "#3B82F6"},
    )
    assert response.status_code == 422  # Validation error

    # Invalid color format
    response = await client.post(
        "/api/v1/subjects/",
        json={"name": "Valid", "color": "red"},  # Not a hex color
    )
    assert response.status_code == 422
