from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from src.core.config import get_settings


class HFModelSettings(BaseModel):
    model_name: str = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"
    model_version: str = "1.0.0-hf"
    local_files_only: bool = True
    max_length: int = 512
    device: int = -1


class LLMHttpSettings(BaseModel):
    model_name: str = "gpt-4o-mini"
    model_version: str = "2024-07-18"
    timeout_seconds: float = 8.0
    max_tokens: int = 512


class FallbackSemanticSettings(BaseModel):
    model_name: str = "yubi-contextual-lexical-v1"
    model_version: str = "1.0.0-deterministic-fallback"


class AIThresholds(BaseModel):
    confirmed_confidence: float = Field(default=0.78, ge=0.0, le=1.0)
    uncertain_confidence: float = Field(default=0.52, ge=0.0, le=1.0)
    max_utterances_per_call: int = Field(default=40, ge=1, le=500)
    concurrency_limit: int = Field(default=4, ge=1, le=64)
    inference_timeout_seconds: float = Field(default=8.0, ge=0.5, le=120.0)


class AIModelConfig(BaseModel):
    provider_mode: str = "hybrid_fallback"
    huggingface: HFModelSettings = Field(default_factory=HFModelSettings)
    llm_http: LLMHttpSettings = Field(default_factory=LLMHttpSettings)
    fallback_semantic: FallbackSemanticSettings = Field(
        default_factory=FallbackSemanticSettings
    )
    thresholds: AIThresholds = Field(default_factory=AIThresholds)


def load_ai_model_config(config_path: str | None = None) -> AIModelConfig:
    settings = get_settings()
    path = Path(config_path or settings.ai_models_config_path)
    raw: dict[str, Any] = {}
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        raw = loaded.get("model_config", {})

    cfg = AIModelConfig(**raw)
    # Apply explicit runtime environment overrides
    if settings.ai_provider_mode:
        cfg.provider_mode = settings.ai_provider_mode
    cfg.huggingface.local_files_only = settings.hf_local_files_only
    cfg.thresholds.concurrency_limit = settings.ai_concurrency_limit
    cfg.thresholds.inference_timeout_seconds = settings.ai_inference_timeout_seconds
    if settings.llm_model_name:
        cfg.llm_http.model_name = settings.llm_model_name
    return cfg
