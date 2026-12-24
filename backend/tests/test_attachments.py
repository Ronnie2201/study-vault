from io import BytesIO
from zipfile import ZipFile

import pytest


@pytest.mark.asyncio
async def test_upload_list_download_and_delete_attachment(
    client, monkeypatch, tmp_path
):
    from app.config import settings

    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path))
    monkeypatch.setattr(settings, "s3_bucket_name", None)
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "History", "color": "#3B82F6"},
    )

    upload = await client.post(
        f"/api/v1/subjects/{subject.json()['id']}/attachments",
        files={"file": ("slides.pdf", b"%PDF-1.7 sample", "application/pdf")},
    )

    assert upload.status_code == 201
    attachment = upload.json()
    assert attachment["filename"] == "slides.pdf"
    assert attachment["size_bytes"] == len(b"%PDF-1.7 sample")
    listed = await client.get(
        f"/api/v1/subjects/{subject.json()['id']}/attachments"
    )
    assert len(listed.json()) == 1

    downloaded = await client.get(
        f"/api/v1/attachments/{attachment['id']}/download"
    )
    assert downloaded.content == b"%PDF-1.7 sample"
    preview = await client.get(
        f"/api/v1/attachments/{attachment['id']}/preview"
    )
    assert preview.status_code == 200
    assert preview.headers["content-type"] == "application/pdf"
    assert preview.headers["content-disposition"].startswith("inline;")

    deleted = await client.delete(f"/api/v1/attachments/{attachment['id']}")
    assert deleted.status_code == 204
    missing = await client.get(f"/api/v1/attachments/{attachment['id']}/download")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_upload_rejects_unapproved_file_type(client):
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "History", "color": "#3B82F6"},
    )
    response = await client.post(
        f"/api/v1/subjects/{subject.json()['id']}/attachments",
        files={"file": ("payload.exe", b"bad", "application/octet-stream")},
    )
    assert response.status_code == 415


@pytest.mark.asyncio
async def test_upload_rejects_files_above_size_limit(client, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path))
    monkeypatch.setattr(settings, "s3_bucket_name", None)
    monkeypatch.setattr(settings, "max_upload_size_bytes", 4)
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "History", "color": "#3B82F6"},
    )
    response = await client.post(
        f"/api/v1/subjects/{subject.json()['id']}/attachments",
        files={"file": ("slides.pdf", b"12345", "application/pdf")},
    )
    assert response.status_code == 413
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_office_files_can_be_previewed_as_text(client, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path))
    monkeypatch.setattr(settings, "s3_bucket_name", None)
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "History", "color": "#3B82F6"},
    )
    subject_id = subject.json()["id"]
    files = [
        (
            "lecture.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "word/document.xml",
            (
                '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>'
                "Exam review</w:t></w:r></w:p></w:body></w:document>"
            ),
            "Document",
            "Exam review",
        ),
        (
            "slides.pptx",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "ppt/slides/slide1.xml",
            (
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/'
                'presentationml/2006/main" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                "<a:p><a:r><a:t>Primary causes</a:t></a:r></a:p></p:sld>"
            ),
            "Slide 1",
            "Primary causes",
        ),
    ]

    for filename, content_type, xml_path, xml_text, heading, expected_text in files:
        archive_buffer = BytesIO()
        with ZipFile(archive_buffer, "w") as archive:
            archive.writestr(xml_path, xml_text)
        upload = await client.post(
            f"/api/v1/subjects/{subject_id}/attachments",
            files={
                "file": (
                    filename,
                    archive_buffer.getvalue(),
                    content_type,
                )
            },
        )
        assert upload.status_code == 201

        response = await client.get(
            f"/api/v1/attachments/{upload.json()['id']}/preview"
        )

        assert response.status_code == 200
        assert response.json()["sections"][0]["heading"] == heading
        assert expected_text in response.json()["sections"][0]["content"]


@pytest.mark.asyncio
async def test_preview_rejects_corrupt_office_archive(client, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path))
    monkeypatch.setattr(settings, "s3_bucket_name", None)
    subject = await client.post(
        "/api/v1/subjects/",
        json={"name": "History", "color": "#3B82F6"},
    )
    upload = await client.post(
        f"/api/v1/subjects/{subject.json()['id']}/attachments",
        files={
            "file": (
                "broken.docx",
                b"not a zip archive",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    response = await client.get(
        f"/api/v1/attachments/{upload.json()['id']}/preview"
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_user_cannot_list_files_for_another_users_subject(
    client, test_db, other_user
):
    from app.models import Subject

    subject = Subject(user_id=other_user.id, name="Private", color="#3B82F6")
    test_db.add(subject)
    test_db.commit()

    response = await client.get(f"/api/v1/subjects/{subject.id}/attachments")

    assert response.status_code == 404
