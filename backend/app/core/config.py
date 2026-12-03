from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_FALLBACK_SECRET = "dev-only-secret-change-me-dev-only-secret"  # noqa: S105 - refused outside development


class Settings(BaseSettings):
    """Application settings, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Nirikshak"
    environment: str = "development"

    database_url: str = "postgresql+asyncpg://nirikshak:nirikshak@localhost:5432/nirikshak"

    # Secret used to sign login tokens. Must be a long random value outside development.
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    session_cookie_name: str = "nk_session"
    cookie_secure: bool = False

    # Comma-separated list of allowed browser origins.
    cors_origins: str = "http://localhost:3000"

    # Login protection
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    # First owner account, created on startup when no owner exists yet.
    owner_email: str | None = None
    owner_password: str | None = None
    owner_name: str = "Platform Owner"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def validate_for_runtime(self) -> None:
        if self.environment != "development" and len(self.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters outside development")
        if not self.jwt_secret:
            self.jwt_secret = DEV_FALLBACK_SECRET


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_for_runtime()
    return settings
