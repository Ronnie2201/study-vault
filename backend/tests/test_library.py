import pytest


@pytest.mark.asyncio
async def test_library_lists_new_pdfs_and_matches_subjects(
    client, monkeypatch, tmp_path
):
    from app.config import settings

    monkeypatch.setattr(settings, "shared_pdfs_directory", str(tmp_path))
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Real Analysis", "color": "#3B82F6"},
    )
    assert subject.status_code == 201

    pdf = tmp_path / "BasicRealAnalysis.pdf"
    pdf.write_bytes(b"%PDF-1.7 sample")
    response = await client.get("/api/v1/library/pdfs")

    assert response.status_code == 200
    assert len(response.json()) == 1
    listed_pdf = response.json()[0]
    assert len(listed_pdf["id"]) == 32
    assert listed_pdf["filename"] == "BasicRealAnalysis.pdf"
    assert listed_pdf["size_bytes"] == len(b"%PDF-1.7 sample")
    assert listed_pdf["matched_subjects"] == ["Real Analysis"]
    assert listed_pdf["matched_fields"] == ["Mathematics"]

    added_pdf = tmp_path / "unmatched.pdf"
    added_pdf.write_bytes(b"%PDF-1.7 new")
    refreshed = await client.get("/api/v1/library/pdfs")
    assert len(refreshed.json()) == 2


@pytest.mark.asyncio
async def test_library_serves_only_indexed_pdf_paths(client, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "shared_pdfs_directory", str(tmp_path))
    pdf = tmp_path / "lecture.pdf"
    pdf.write_bytes(b"%PDF-1.7 sample")
    listed = await client.get("/api/v1/library/pdfs")
    pdf_id = listed.json()[0]["id"]

    response = await client.get(f"/api/v1/library/pdfs/{pdf_id}")

    assert response.status_code == 200
    assert response.content == b"%PDF-1.7 sample"
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline;")

    missing = await client.get("/api/v1/library/pdfs/../../etc/passwd")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_subject_pdf_suggestions_linking_and_source_notes(
    client, monkeypatch, tmp_path
):
    from app.config import settings

    monkeypatch.setattr(settings, "shared_pdfs_directory", str(tmp_path))
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Real Analysis", "color": "#3B82F6"},
    )
    subject_id = subject.json()["id"]
    (tmp_path / "RealAnalysis_Chapter1.pdf").write_bytes(b"%PDF-1.7 sample")

    suggestions = await client.get(f"/api/v1/library/subjects/{subject_id}/pdfs")
    assert suggestions.status_code == 200
    assert suggestions.json()[0]["suggested"] is True
    pdf_id = suggestions.json()[0]["id"]

    linked = await client.post(f"/api/v1/library/subjects/{subject_id}/pdfs/{pdf_id}")
    assert linked.status_code == 204

    note = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={
            "title": "Chapter 1",
            "content": "Key definitions",
            "library_pdf_id": pdf_id,
        },
    )
    assert note.status_code == 201
    assert note.json()["library_pdf_id"] == pdf_id

    unlinked = await client.delete(
        f"/api/v1/library/subjects/{subject_id}/pdfs/{pdf_id}"
    )
    assert unlinked.status_code == 204
    retained_note = await client.get(f"/api/v1/notes/{note.json()['id']}")
    assert retained_note.json()["library_pdf_id"] is None

    other_subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Linear Algebra", "color": "#3B82F6"},
    )
    unlinked_note = await client.post(
        f"/api/v1/subjects/{other_subject.json()['id']}/notes",
        json={
            "title": "Invalid source",
            "content": "",
            "library_pdf_id": pdf_id,
        },
    )
    assert unlinked_note.status_code == 404


@pytest.mark.asyncio
async def test_library_deduplicates_equal_pdf_bytes_and_preserves_links(
    client, monkeypatch, tmp_path
):
    from app.config import settings

    monkeypatch.setattr(settings, "shared_pdfs_directory", str(tmp_path))
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Linear Algebra", "color": "#3B82F6"},
    )
    subject_id = subject.json()["id"]
    original = tmp_path / "2017-Linear-Algebra-2.pdf"
    original.write_bytes(b"%PDF-1.7 identical course book")
    first_scan = await client.get("/api/v1/library/pdfs")
    pdf_id = first_scan.json()[0]["id"]
    linked = await client.post(f"/api/v1/library/subjects/{subject_id}/pdfs/{pdf_id}")
    assert linked.status_code == 204
    note = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={
            "title": "Page notes",
            "content": "Matrices",
            "library_pdf_id": pdf_id,
            "page_number": 9,
        },
    )
    assert note.status_code == 201
    assert note.json()["page_number"] == 9
    progress = await client.put(
        f"/api/v1/library/pdfs/{pdf_id}/progress",
        json={"page_number": 14},
    )
    assert progress.status_code == 200

    (tmp_path / "2017-Linear-Algebra-2 (1).pdf").write_bytes(original.read_bytes())
    refreshed = await client.get("/api/v1/library/pdfs")

    assert len(refreshed.json()) == 1
    assert refreshed.json()[0]["id"] == pdf_id
    assert refreshed.json()[0]["linked_subject_ids"] == [subject_id]
    retained_note = await client.get(f"/api/v1/notes/{note.json()['id']}")
    assert retained_note.json()["library_pdf_id"] == pdf_id
    retained_progress = await client.get(f"/api/v1/library/pdfs/{pdf_id}/progress")
    assert retained_progress.json()["page_number"] == 14


@pytest.mark.asyncio
async def test_link_all_matched_library_pdfs(client, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "shared_pdfs_directory", str(tmp_path))
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Computer Networks", "code": "SCO300", "color": "#3B82F6"},
    )
    (tmp_path / "SCO300-Computer-Networks-Module.pdf").write_bytes(b"%PDF-1.7 one")
    (tmp_path / "SCO300-Past-Papers.pdf").write_bytes(b"%PDF-1.7 two")

    linked = await client.post("/api/v1/library/link-matched")

    assert linked.status_code == 200
    assert linked.json()["linked_count"] == 2
    refreshed = await client.get("/api/v1/library/pdfs")
    assert all(
        subject.json()["id"] in item["linked_subject_ids"] for item in refreshed.json()
    )
    repeated = await client.post("/api/v1/library/link-matched")
    assert repeated.json()["linked_count"] == 0


@pytest.mark.asyncio
async def test_library_reading_progress_is_private_to_each_user(
    client, app, other_user, monkeypatch, tmp_path
):
    from app.config import settings
    from app.deps import get_current_user

    monkeypatch.setattr(settings, "shared_pdfs_directory", str(tmp_path))
    (tmp_path / "textbook.pdf").write_bytes(b"%PDF-1.7 sample")
    pdf_id = (await client.get("/api/v1/library/pdfs")).json()[0]["id"]
    saved = await client.put(
        f"/api/v1/library/pdfs/{pdf_id}/progress",
        json={"page_number": 9},
    )
    assert saved.status_code == 200
    assert saved.json()["page_number"] == 9

    app.dependency_overrides[get_current_user] = lambda: other_user
    other_user_progress = await client.get(f"/api/v1/library/pdfs/{pdf_id}/progress")
    assert other_user_progress.status_code == 200
    assert other_user_progress.json()["page_number"] == 1
