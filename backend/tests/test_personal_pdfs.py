import pytest


@pytest.mark.asyncio
async def test_private_pdf_upload_matching_dedup_and_note_linking(
    client, monkeypatch, tmp_path
):
    from app.config import settings

    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path / "uploads"))
    subject = await client.post(
        "/api/v1/subjects/",
        json={
            "name": "Probability and Statistics",
            "code": "STA204",
            "color": "#3B82F6",
        },
    )
    subject_id = subject.json()["id"]
    content = b"%PDF-1.7 private course handout"
    upload = await client.post(
        "/api/v1/personal-pdfs/inbox",
        files={"file": ("STA204_Distributions.pdf", content, "application/pdf")},
    )

    assert upload.status_code == 201
    pdf = upload.json()
    assert pdf["subject_id"] == subject_id
    assert pdf["classification_reason"] == "filename_course_code_match"

    duplicate = await client.post(
        "/api/v1/personal-pdfs/inbox",
        files={"file": ("another-name.pdf", content, "application/pdf")},
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["id"] == pdf["id"]

    content_response = await client.get(f"/api/v1/personal-pdfs/{pdf['id']}/content")
    assert content_response.status_code == 200
    assert content_response.content == content
    assert content_response.headers["content-type"] == "application/pdf"
    assert content_response.headers["content-disposition"].startswith("inline;")

    note = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={
            "title": "Distribution notes",
            "content": "Review the examples",
            "personal_pdf_id": pdf["id"],
        },
    )
    assert note.status_code == 201
    assert note.json()["personal_pdf_id"] == pdf["id"]

    deleted = await client.delete(f"/api/v1/personal-pdfs/{pdf['id']}")
    assert deleted.status_code == 204
    retained_note = await client.get(f"/api/v1/notes/{note.json()['id']}")
    assert retained_note.json()["personal_pdf_id"] is None


@pytest.mark.asyncio
async def test_private_pdf_is_not_visible_to_another_user(
    client, app, other_user, monkeypatch, tmp_path
):
    from app.config import settings
    from app.deps import get_current_user

    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path / "uploads"))
    upload = await client.post(
        "/api/v1/personal-pdfs/inbox",
        files={"file": ("unmatched.pdf", b"%PDF-1.7 private", "application/pdf")},
    )
    assert upload.status_code == 201
    pdf_id = upload.json()["id"]

    app.dependency_overrides[get_current_user] = lambda: other_user
    hidden = await client.get(f"/api/v1/personal-pdfs/{pdf_id}/content")
    assert hidden.status_code == 404


@pytest.mark.asyncio
async def test_uncertain_text_match_stays_in_private_inbox(
    client, monkeypatch, tmp_path
):
    from app import pdf_matching
    from app.config import settings

    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path / "uploads"))
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "Data Structures", "color": "#3B82F6"},
    )
    subject_id = subject.json()["id"]
    note = await client.post(
        f"/api/v1/subjects/{subject_id}/notes",
        json={"title": "Balanced tree rotations", "content": ""},
    )
    assert note.status_code == 201
    monkeypatch.setattr(
        pdf_matching,
        "_extract_first_pages",
        lambda _content: ("Balanced tree insertion and lookup", "text_extracted"),
    )

    upload = await client.post(
        "/api/v1/personal-pdfs/inbox",
        files={"file": ("Lecture3.pdf", b"%PDF-1.7 sample", "application/pdf")},
    )

    assert upload.status_code == 201
    assert upload.json()["subject_id"] is None
    assert upload.json()["suggested_subject_id"] == subject_id
    assert upload.json()["classification_reason"] == "text_keyword_match"


@pytest.mark.asyncio
async def test_personal_pdf_reading_progress_requires_pdf_ownership(
    client, app, other_user
):
    from app.deps import get_current_user

    upload = await client.post(
        "/api/v1/personal-pdfs/inbox",
        files={"file": ("unmatched.pdf", b"%PDF-1.7 private", "application/pdf")},
    )
    pdf_id = upload.json()["id"]

    initial = await client.get(f"/api/v1/personal-pdfs/{pdf_id}/progress")
    assert initial.status_code == 200
    assert initial.json()["page_number"] == 1
    saved = await client.put(
        f"/api/v1/personal-pdfs/{pdf_id}/progress",
        json={"page_number": 12},
    )
    assert saved.status_code == 200
    assert saved.json()["page_number"] == 12

    app.dependency_overrides[get_current_user] = lambda: other_user
    hidden = await client.get(f"/api/v1/personal-pdfs/{pdf_id}/progress")
    assert hidden.status_code == 404
