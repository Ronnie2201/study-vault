from io import BytesIO
from unittest.mock import Mock, call

from app.config import Settings, settings
from app.storage import delete_upload, load_upload, save_upload


def test_r2_settings_default_to_auto_and_allow_missing_credentials(monkeypatch):
    for name in (
        "S3_BUCKET_NAME",
        "S3_BUCKET",
        "S3_ENDPOINT_URL",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_REGION",
    ):
        monkeypatch.delenv(name, raising=False)

    config = Settings(_env_file=None)

    assert config.s3_bucket_name is None
    assert config.s3_endpoint_url is None
    assert config.aws_access_key_id is None
    assert config.aws_secret_access_key is None
    assert config.aws_region == "auto"

    monkeypatch.setenv("S3_BUCKET", "legacy-bucket-name")
    assert Settings(_env_file=None).s3_bucket_name == "legacy-bucket-name"


def test_upload_operations_use_the_r2_client_configuration(monkeypatch):
    client = Mock()
    client.get_object.return_value = {"Body": BytesIO(b"stored file")}
    client_factory = Mock(return_value=client)
    monkeypatch.setattr("app.storage.boto3.client", client_factory)
    monkeypatch.setattr(settings, "s3_bucket_name", "study-vault")
    monkeypatch.setattr(
        settings, "s3_endpoint_url", "https://account.r2.cloudflarestorage.com"
    )
    monkeypatch.setattr(settings, "aws_access_key_id", "access-key")
    monkeypatch.setattr(settings, "aws_secret_access_key", "secret-key")
    monkeypatch.setattr(settings, "aws_region", "auto")

    save_upload("notes/example.pdf", b"stored file")
    assert load_upload("notes/example.pdf") == b"stored file"
    delete_upload("notes/example.pdf")

    client.put_object.assert_called_once_with(
        Bucket="study-vault", Key="notes/example.pdf", Body=b"stored file"
    )
    client.get_object.assert_called_once_with(
        Bucket="study-vault", Key="notes/example.pdf"
    )
    client.delete_object.assert_called_once_with(
        Bucket="study-vault", Key="notes/example.pdf"
    )
    expected_config = {
        "endpoint_url": "https://account.r2.cloudflarestorage.com",
        "aws_access_key_id": "access-key",
        "aws_secret_access_key": "secret-key",
        "region_name": "auto",
    }
    assert client_factory.call_args_list == [
        call("s3", **expected_config),
        call("s3", **expected_config),
        call("s3", **expected_config),
    ]
