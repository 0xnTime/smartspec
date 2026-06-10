import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/plataforma",
)

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-insecure-change-me-in-prod")
JWT_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_HOURS = int(os.environ.get("JWT_EXPIRE_HOURS", "8"))

SESSION_COOKIE_NAME = os.environ.get("SESSION_COOKIE_NAME", "session")
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
COOKIE_SAMESITE = os.environ.get("COOKIE_SAMESITE", "strict")

MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", "http://minio:9000")
MINIO_PUBLIC_ENDPOINT = os.environ.get("MINIO_PUBLIC_ENDPOINT", "http://localhost:9000")
MINIO_ACCESS_KEY = os.environ.get("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.environ.get("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.environ.get("MINIO_BUCKET", "attachments")
MINIO_REGION = os.environ.get("MINIO_REGION", "us-east-1")

MAX_ATTACHMENT_BYTES = int(os.environ.get("MAX_ATTACHMENT_BYTES", str(25 * 1024 * 1024)))

ATTACHMENT_URL_EXPIRY_SECONDS = int(
    os.environ.get("ATTACHMENT_URL_EXPIRY_SECONDS", "300")
)


EVENTS_MAX_BATCH = int(os.environ.get("EVENTS_MAX_BATCH", "500"))
