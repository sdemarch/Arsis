import os
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def application_version() -> str:
    """Read the version from the backend manifest."""

    manifest = PROJECT_ROOT / "backend" / "pyproject.toml"
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if line.startswith("version = "):
            return line.removeprefix("version = ").strip().strip('"')
    return "0.0.0"


DEFAULT_ENV_PROFILE = ".env.local"


def environment_files() -> tuple[Path, Path]:
    """Return the shared .env and the selected database profile, in load order.

    .env holds shared app settings and the variables pulled by the Neon CLI
    (`neon checkout`); the profile (.env.local by default, or ARSIS_ENV_FILE such as
    .env.neon-dev) is loaded after it and wins. Real environment variables win over both.
    """

    selected = os.environ.get("ARSIS_ENV_FILE")
    profile = PROJECT_ROOT / (selected or DEFAULT_ENV_PROFILE)
    if selected and not profile.is_file():
        raise RuntimeError(f"ARSIS_ENV_FILE points to a missing file: {profile}")
    return PROJECT_ROOT / ".env", profile


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=environment_files(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    app_secret_key: str = Field(default="local-development-secret-key-change-me", min_length=32)
    # PostgreSQL. DATABASE_URL connects as arsis_app (RLS applies; on Neon the -pooler
    # host); PLATFORM_DATABASE_URL as arsis_platform, for provisioning only.
    database_url: str = "postgresql://arsis_app@localhost:5432/arsis"
    platform_database_url: str | None = None
    database_pool_size: int = Field(default=5, ge=1, le=50)
    # Until users can switch association, every request works in this one.
    association_slug: str = Field(default="associazione", pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    association_name: str = "Associazione"
    # Scheduled instants (activities, lessons) are exchanged in this time zone.
    app_timezone: str = "Europe/Rome"
    serve_frontend: bool = False
    frontend_dist_dir: Path | None = None
    allowed_origins: str = "http://localhost:4200"
    access_token_ttl: int = Field(default=900, ge=60, le=3600)
    refresh_token_ttl: int = Field(default=2_592_000, ge=300, le=31_536_000)
    refresh_cookie_name: str = "arsis_refresh_token"
    log_level: str = "INFO"
    app_version: str = Field(default_factory=application_version, pattern=r"^\d+\.\d+\.\d+$")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def frontend_dir(self) -> Path:
        path = (
            self.frontend_dist_dir or PROJECT_ROOT / "frontend" / "dist" / "arsis" / "browser"
        ).expanduser()
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path.resolve()

    @property
    def refresh_cookie_secure(self) -> bool:
        return self.app_env.lower() in {"production", "staging"}

    @model_validator(mode="after")
    def require_production_secret(self) -> Self:
        if self.app_env.lower() in {"production", "staging"} and (
            "change-me" in self.app_secret_key.lower()
            or self.app_secret_key == "replace-with-at-least-32-random-characters"
        ):
            raise ValueError("APP_SECRET_KEY deve essere casuale in staging e produzione")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
