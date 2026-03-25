from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="allow",
    )

    db_host: str
    db_port: int = 5432
    db_user: str
    db_password: str
    db_name: str

    app_secret_key: str
    frontend_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"

    @property
    def _encoded_password(self) -> str:
        from urllib.parse import quote_plus
        return quote_plus(self.db_password)

    @property
    def db_uri(self) -> str:
        """Sync URI (psycopg2) — for local SQLAlchemy."""
        return (
            f"postgresql+psycopg2://{self.db_user}:{self._encoded_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def db_uri(self) -> str:
        """Async URI (asyncpg) — for ADK DatabaseSessionService."""
        return (
            f"postgresql+asyncpg://{self.db_user}:{self._encoded_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()  # type: ignore
