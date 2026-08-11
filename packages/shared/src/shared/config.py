from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    # Cookie settings - overridden via env for production.
    cookie_secure: bool = False
    cookie_samesite: str = "lax"

    # API skips authentication when `false`
    auth_enabled: bool = True
    dev_user_email: str = "test@test.com"

    # Async job infrastructure.
    redis_url: str = "redis://localhost:6379/0"
    pipeline_url: str = "http://localhost:9000"
    upload_dir: str = "./uploads"

    @property
    def sync_database_url(self) -> str:
        """Sync (psycopg) URL derived from the async (asyncpg) one.

        The API uses the async engine; the Celery worker uses sync.
        """
        return self.database_url.replace("+asyncpg", "+psycopg")


settings = Settings()
