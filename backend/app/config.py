"""Application configuration.

Settings are read from environment variables (with `.env` file support via
pydantic-settings). Never hardcode secrets here — this module only defines
the shape of configuration and safe defaults for non-sensitive values.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings.

    All secrets (DB credentials, API keys, signing keys) must be supplied via
    environment variables or a local `.env` file that is git-ignored.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    APP_NAME: str = "Tharunam"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # CORS
    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Database
    DATABASE_URL: str

    # Auth
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    FRONTEND_URL: str = "http://localhost:5173"

    # Celery / Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Object storage (S3-compatible, e.g. self-hosted MinIO or a real S3/R2)
    # S3_ENDPOINT_URL: used by the backend/worker containers for actual
    # upload/download traffic - typically an internal Docker service name
    # (e.g. http://minio:9000), never reachable from a browser.
    # S3_PUBLIC_ENDPOINT_URL: used only when generating presigned download
    # URLs handed to the browser - must be a publicly reachable URL (e.g.
    # https://storage.example.com). Falls back to S3_ENDPOINT_URL if unset,
    # which is correct for a real cloud provider (S3/R2) where the same
    # endpoint is reachable from everywhere.
    S3_ENDPOINT_URL: str = ""
    S3_PUBLIC_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_BUCKET_NAME: str = "tharunam-media"
    # Path-style addressing (bucket in the URL path, not a subdomain) is
    # required for MinIO and most self-hosted S3-compatible servers; real
    # AWS S3 works with either, so this can stay True universally here.
    S3_USE_PATH_STYLE: bool = True

    # Transcription / LLM providers
    WHISPER_API_KEY: str = ""
    LLM_API_KEY: str = ""

    # Dodo Payments
    DODO_API_KEY: str = ""
    DODO_WEBHOOK_SECRET: str = ""

    # Email
    EMAIL_PROVIDER_API_KEY: str = ""


settings = Settings()
