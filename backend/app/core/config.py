from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
BASE_DIR = Path(__file__).resolve().parents[3]
_ENV_FILE = BACKEND_DIR / ".env"
load_dotenv(_ENV_FILE if _ENV_FILE.exists() else BASE_DIR / ".env")

_DEV_FALLBACK_JWT_SECRET = secrets.token_urlsafe(48)


class Settings:
    """Application settings loaded from environment variables without exposing secrets."""

    def __init__(self) -> None:
        self.environment: str = os.getenv("ENVIRONMENT", "development").strip().lower()
        self.backend_host: str = os.getenv("BACKEND_HOST", "127.0.0.1").strip()
        self.backend_port: int = int(os.getenv("BACKEND_PORT", "8002"))
        self.frontend_port: int = int(os.getenv("FRONTEND_PORT", "5174"))
        self.frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5174").strip()
        extra_origins = os.getenv("CORS_ORIGINS", "")
        origins = [self.frontend_origin, "http://127.0.0.1:5174"]
        if extra_origins:
            origins.extend([o.strip() for o in extra_origins.split(",") if o.strip()])
        # Preserve order while deduplicating
        self.cors_origins: list[str] = list(dict.fromkeys(origins))

        env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
        self.jwt_secret_from_env: bool = bool(env_secret)
        self.jwt_secret_key: str = env_secret if env_secret else _DEV_FALLBACK_JWT_SECRET
        self.jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256").strip()
        self.access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
        self.refresh_token_expire_days: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
        self.reset_token_expire_minutes: int = int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", "30"))

        self.max_upload_size_bytes: int = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(50 * 1024 * 1024)))
        self.upload_dir: Path = BASE_DIR / "data" / "uploads"
        self.processed_dir: Path = BASE_DIR / "data" / "processed"
        self.models_dir: Path = BASE_DIR / "models"
        self.reports_dir: Path = BASE_DIR / "data" / "reports"
        self.raw_dir: Path = BASE_DIR / "data" / "raw"

        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
