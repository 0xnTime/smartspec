from __future__ import annotations

from typing import BinaryIO

from app import config

_client = None
_public_client = None


def _build_client(endpoint_url: str):
    import boto3  
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=config.MINIO_ACCESS_KEY,
        aws_secret_access_key=config.MINIO_SECRET_KEY,
        region_name=config.MINIO_REGION,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def get_client():
    global _client
    if _client is None:
        _client = _build_client(config.MINIO_ENDPOINT)
    return _client


def get_public_client():
    global _public_client
    if _public_client is None:
        _public_client = _build_client(config.MINIO_PUBLIC_ENDPOINT)
    return _public_client


def ensure_bucket() -> None:
    from botocore.exceptions import ClientError

    client = get_client()
    bucket = config.MINIO_BUCKET
    try:
        client.head_bucket(Bucket=bucket)
        return
    except ClientError:
        pass
    try:
        client.create_bucket(Bucket=bucket)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            raise


def put_object(key: str, fileobj: BinaryIO, content_type: str) -> None:
    get_client().upload_fileobj(
        fileobj,
        config.MINIO_BUCKET,
        key,
        ExtraArgs={"ContentType": content_type},
    )


def presigned_get_url(key: str, expires: int | None = None) -> str:
    if expires is None:
        expires = config.ATTACHMENT_URL_EXPIRY_SECONDS
    return get_public_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": config.MINIO_BUCKET, "Key": key},
        ExpiresIn=expires,
    )


def delete_object(key: str) -> None:
    get_client().delete_object(Bucket=config.MINIO_BUCKET, Key=key)
