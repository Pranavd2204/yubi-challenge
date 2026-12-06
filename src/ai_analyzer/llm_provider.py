import json
from typing import Any

import httpx

from src.ai_analyzer.config import LLMHttpSettings
from src.ai_analyzer.hf_classifier import ModelUnavailableError
from src.core.config import get_settings


class LLMHttpProvider:
    """Optional external/local OpenAI-compatible HTTP provider with strict JSON validation."""

    def __init__(self, cfg: LLMHttpSettings):
        self.cfg = cfg

    def analyze_transcript(
        self, turns: list[dict[str, Any]], policy_descriptions: list[dict[str, str]]
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        base_url = settings.llm_api_base_url.strip()
        if not base_url:
            raise ModelUnavailableError("LLM_API_BASE_URL is not configured.")

        headers = {"Content-Type": "application/json"}
        if settings.llm_api_key:
            headers["Authorization"] = f"Bearer {settings.llm_api_key}"

        system_prompt = (
            "You are a strict financial voice compliance auditor. Return ONLY JSON with key "
            "'findings': list of {policy_id, violation_category, severity, evidence, "
            "turn_index, speaker, confidence_score, rationale}. Copy 'evidence' verbatim from transcript."
        )
        user_payload = {
            "policies": policy_descriptions,
            "transcript_turns": turns[:40],
        }

        try:
            with httpx.Client(timeout=self.cfg.timeout_seconds) as client:
                resp = client.post(
                    f"{base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json={
                        "model": self.cfg.model_name,
                        "temperature": 0.0,
                        "max_tokens": self.cfg.max_tokens,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": json.dumps(user_payload)},
                        ],
                    },
                )
                resp.raise_for_status()
                body = resp.json()
                content = body["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                findings = parsed.get("findings", [])
                if not isinstance(findings, list):
                    raise ValueError("LLM 'findings' field is not a list")
                return findings
        except Exception as exc:
            raise ModelUnavailableError(f"LLM HTTP provider failed: {exc}") from exc
