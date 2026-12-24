from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from .config import settings


def _get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url or None,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
        region_name=settings.aws_region,
    )


def save_upload(storage_key: str, content: bytes) -> None:
    if settings.s3_bucket_name:
        _get_s3_client().put_object(
            Bucket=settings.s3_bucket_name,
            Key=storage_key,
            Body=content,
        )
        return

    upload_directory = Path(settings.uploads_directory)
    upload_directory.mkdir(parents=True, exist_ok=True)
    (upload_directory / storage_key).write_bytes(content)


def load_upload(storage_key: str) -> bytes:
    if settings.s3_bucket_name:
        try:
            response = _get_s3_client().get_object(
                Bucket=settings.s3_bucket_name,
                Key=storage_key,
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] in {"NoSuchKey", "404"}:
                raise FileNotFoundError(storage_key) from exc
            raise
        return response["Body"].read()

    return (Path(settings.uploads_directory) / storage_key).read_bytes()


def delete_upload(storage_key: str) -> None:
    if settings.s3_bucket_name:
        _get_s3_client().delete_object(
            Bucket=settings.s3_bucket_name,
            Key=storage_key,
        )
        return

    (Path(settings.uploads_directory) / storage_key).unlink(missing_ok=True)
