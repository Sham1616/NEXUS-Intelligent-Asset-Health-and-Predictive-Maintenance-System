from functools import lru_cache
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_INSECURE_SECRETS = {
    "",
    "nexus-dev-secret-key-please-override-in-production-32chars",
    "change-this-to-a-strong-random-secret-key-at-least-32-chars",
    "nexus-docker-dev-secret-override-in-production",
    "secret",
}


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    ENVIRONMENT: str = "development"
    APP_NAME: str = "NEXUS – Intelligent Asset Health & Predictive Maintenance System"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api"

    DATABASE_URL: str = "sqlite:///./nexus_dev.db"
    SECRET_KEY: str = "nexus-dev-secret-key-please-override-in-production-32chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    MODEL_PATH: str = "app/ml/artifacts/model_bundle.joblib"
    METRICS_PATH: str = "app/ml/artifacts/metrics.json"

    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_API_BASE: str = "https://api.openai.com/v1"

    FRONTEND_URL: str = "http://localhost:5173"
    MAX_CSV_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    SIMULATOR_INTERVAL_SECONDS: int = 15

    # Minimum sensor readings & distinct core sensor types before ML predictions run
    MIN_PREDICTION_READINGS: int = 3
    MIN_DISTINCT_CORE_SENSORS: int = 3
    STALE_THRESHOLD_MINUTES: int = 60
    DELAYED_READING_MINUTES: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            if self.SECRET_KEY in _INSECURE_SECRETS or len(self.SECRET_KEY.strip()) < 32:
                raise ValueError(
                    "In production, SECRET_KEY must be set to a strong unique secret (>= 32 chars)."
                )
            if "nexus_password" in self.DATABASE_URL or "postgres:postgres" in self.DATABASE_URL:
                raise ValueError(
                    "In production, DATABASE_URL must not use default/placeholder credentials."
                )
        return self

    @property
    def cors_origins(self) -> List[str]:
        origins = [
            self.FRONTEND_URL,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
        # Deduplicate while preserving order
        return list(dict.fromkeys(o.strip() for o in origins if o.strip()))


@lru_cache()
def get_settings() -> Settings:
    return Settings()
