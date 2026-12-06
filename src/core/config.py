from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "voiceguard-ai"
    app_env: str = "development"
    log_level: str = "INFO"

    # Security, Auth & Access Controls
    api_key: str = "dev-yubi-safety-key"
    require_api_key: bool = False
    jwt_secret_key: str = "dev-voiceguard-jwt-secret-change-in-prod"
    jwt_expire_minutes: int = 720
    default_org_id: str = "org-yubi-demo"
    rate_limit_per_minute: int = 1200
    max_payload_bytes: int = 2 * 1024 * 1024  # 2 MiB
    data_retention_days: int = 90
    redact_pii_in_logs: bool = True

    # Risk Scoring
    critical_risk_threshold: float = 85.0

    # Database
    database_url: str = "sqlite:///./voice_safety_dev.db"
    db_pool_size: int = 20
    db_max_overflow: int = 20

    # Redis & Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    celery_task_always_eager: bool = False
    celery_worker_concurrency: int = 4
    celery_max_retries: int = 3
    audit_lock_ttl_seconds: int = 120

    # Policy & AI Config
    policies_config_path: str = str(
        Path(__file__).resolve().parents[2] / "config" / "policies.yaml"
    )
    ai_models_config_path: str = str(
        Path(__file__).resolve().parents[2] / "config" / "ai_models.yaml"
    )

    # AI Contextual Analyzer
    ai_provider_mode: str = Field(
        default="hybrid_fallback",
        description="hybrid_fallback | huggingface | llm_http | fallback",
    )
    ai_concurrency_limit: int = 4
    ai_inference_timeout_seconds: float = 8.0
    hf_local_files_only: bool = True
    llm_api_base_url: str = ""
    llm_api_key: str = ""
    llm_model_name: str = ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
