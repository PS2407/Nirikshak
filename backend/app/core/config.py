from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

DEV_FALLBACK_SECRET = "dev-only-secret-change-me-dev-only-secret"  # noqa: S105 - refused outside development


class Settings(BaseSettings):
    """Application settings, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Nirikshak"
    environment: str = "development"

    # Either a full DATABASE_URL, or the separate POSTGRES_* parts below. The parts are
    # safer: the password may contain any character (@, #, / …) without breaking the address.
    database_url: str | None = None
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "nirikshak"
    postgres_password: str = "nirikshak"  # noqa: S105 - local development default; Docker sets its own
    postgres_db: str = "nirikshak"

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
    def sqlalchemy_url(self) -> str | URL:
        if self.database_url:
            return self.database_url
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def validate_for_runtime(self) -> None:
        if self.environment != "development" and len(self.jwt_secret) < 32:
            raise RuntimeError(
                f"JWT_SECRET is {len(self.jwt_secret)} characters long; it must be at least 32. "
                "Set a longer random value in .env."
            )
        if not self.jwt_secret:
            self.jwt_secret = DEV_FALLBACK_SECRET


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_for_runtime()
    return settings
