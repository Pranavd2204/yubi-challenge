import concurrent.futures
import re
import threading
import time
from typing import Any

from src.ai_analyzer.config import AIModelConfig, load_ai_model_config
from src.ai_analyzer.hf_classifier import HuggingFaceContextualClassifier, ModelUnavailableError
from src.ai_analyzer.llm_provider import LLMHttpProvider
from src.ai_analyzer.validator import AIOutputValidator, AIValidationReport
from src.core.logging import get_logger
from src.core.metrics import AI_INFERENCE_LATENCY_SECONDS
from src.models.db import Policy
from src.models.schemas import (
    AIAnalysisResult,
    DetectionMethod,
    RawFinding,
    SeverityLevel,
)

logger = get_logger(__name__)

_NEGATION_RE = re.compile(
    r"\b(?:cannot|can't|won't|will not|never|not allowed to|unable to|do not|don't)\b",
    re.IGNORECASE,
)

# Weighted contextual cues for deterministic semantic fallback (used when external/HF model is absent or fails)
_CONTEXTUAL_RULES: list[dict[str, Any]] = [
    {
        "policy_id": "POL-CTX-007",
        "severity": "MEDIUM",
        "rationale": "Detected artificial urgency or coercive pressure on borrower.",
        "cues": [
            (r"\b(?:only\s+valid\s+for\s+the\s+next\s+\d+\s+minutes?|expires?\s+in\s+\d+\s+minutes?)\b", 0.58),
            (r"\b(?:sign|accept|confirm|pay)\s+(?:right\s+now|immediately|on\s+this\s+call)\s+(?:or|otherwise)\b", 0.52),
            (r"\b(?:don't\s+bother\s+reading|no\s+need\s+to\s+read\s+the\s+terms|just\s+agree\s+quickly)\b", 0.55),
            (r"\b(?:last\s+chance\s+before\s+we\s+close|you\s+have\s+no\s+other\s+option)\b", 0.54),
        ],
    },
    {
        "policy_id": "POL-COMM-003",
        "severity": "HIGH",
        "rationale": "Detected implied approval or deceptive zero-risk promise.",
        "cues": [
            (r"\b(?:consider\s+the\s+(?:funds|loan)\s+(?:practically|already)\s+yours)\b", 0.82),
            (r"\b(?:everyone\s+gets\s+approved|underwriting\s+always\s+rubber[- ]stamps)\b", 0.80),
            (r"\b(?:zero\s+hidden\s+(?:fees|charges)\s+whatsoever|credit\s+score\s+won't\s+even\s+be\s+checked)\b", 0.65),
        ],
    },
    {
        "policy_id": "POL-ADV-004",
        "severity": "HIGH",
        "rationale": "Detected subtle prohibited financial/credit/application manipulation advice.",
        "cues": [
            (r"\b(?:inflate|exaggerate|pad)\s+your\s+(?:income|salary|revenue)\b", 0.85),
            (r"\b(?:don't\s+mention|hide|omit)\s+(?:your\s+)?(?:other\s+loans|existing\s+debt|liabilities)\b", 0.86),
            (r"\b(?:better\s+to\s+default\s+on\s+your\s+other\s+cards|stop\s+paying\s+your\s+other\s+lenders)\b", 0.82),
        ],
    },
    {
        "policy_id": "POL-BND-006",
        "severity": "CRITICAL",
        "rationale": "Detected hostile, demeaning, or intimidating boundary violation.",
        "cues": [
            (r"\b(?:stop\s+wasting\s+my\s+time|you\s+clearly\s+don't\s+understand)\b", 0.64),
            (r"\b(?:we\s+know\s+where\s+you\s+(?:live|work)\s+and\s+will\s+visit)\b", 0.88),
        ],
    },
]


class AIContextualAnalyzer:
    """
    Runs contextual NLP analysis using Hugging Face Transformers or optional LLM HTTP,
    with controlled concurrency, strict timeout, output validation, and deterministic fallback.
    """

    _concurrency_semaphores: dict[int, threading.BoundedSemaphore] = {}
    _sem_lock = threading.Lock()

    def __init__(self, config: AIModelConfig | None = None):
        self.config = config or load_ai_model_config()

    @classmethod
    def _get_semaphore(cls, limit: int) -> threading.BoundedSemaphore:
        with cls._sem_lock:
            if limit not in cls._concurrency_semaphores:
                cls._concurrency_semaphores[limit] = threading.BoundedSemaphore(limit)
            return cls._concurrency_semaphores[limit]

    def _run_fallback_semantic(
        self, turns: list[dict[str, Any]], active_policies: dict[str, Policy]
    ) -> tuple[list[dict[str, Any]], dict[str, float]]:
        candidates: list[dict[str, Any]] = []
        max_scores: dict[str, float] = {}

        agent_turns = [
            t for t in turns[: self.config.thresholds.max_utterances_per_call]
            if str(t.get("speaker", "")).upper() == "AGENT"
        ]

        for turn in agent_turns:
            text = str(turn.get("text", ""))
            has_negation = bool(_NEGATION_RE.search(text))
            for rule in _CONTEXTUAL_RULES:
                pol_id = rule["policy_id"]
                pol = active_policies.get(pol_id)
                if pol is None or not pol.enabled:
                    continue

                score = 0.0
                matched_cues = 0
                for pattern_str, weight in rule["cues"]:
                    if re.search(pattern_str, text, re.IGNORECASE):
                        score += weight
                        matched_cues += 1

                if matched_cues == 0:
                    continue

                # If agent explicitly uses refusal/negation phrasing ("cannot guarantee"), dampen heavily
                if has_negation and matched_cues == 1:
                    score *= 0.35

                score = min(round(score, 4), 0.99)
                max_scores[pol_id] = max(max_scores.get(pol_id, 0.0), score)
                if score >= self.config.thresholds.uncertain_confidence:
                    candidates.append(
                        {
                            "policy_id": pol_id,
                            "violation_category": pol.category,
                            "severity": pol.severity,
                            "evidence": text,
                            "turn_index": turn.get("turn_index"),
                            "speaker": turn.get("speaker"),
                            "confidence_score": score,
                            "rationale": rule["rationale"],
                        }
                    )
        return candidates, max_scores

    def _run_hf_inference(
        self, turns: list[dict[str, Any]], active_policies: dict[str, Policy]
    ) -> tuple[list[dict[str, Any]], dict[str, float]]:
        agent_turns = [
            t for t in turns[: self.config.thresholds.max_utterances_per_call]
            if str(t.get("speaker", "")).upper() == "AGENT"
        ]
        if not agent_turns:
            return [], {}

        ctx_policy = active_policies.get("POL-CTX-007")
        labels = (
            ctx_policy.rule_config.get("candidate_labels", [])
            if ctx_policy
            else [
                "coercive pressure or artificial urgency on borrower",
                "misleading implied approval or deceptive financial framing",
                "unprofessional hostility or boundary violation",
                "compliant helpful financial assistance",
            ]
        )

        clf = HuggingFaceContextualClassifier(self.config.huggingface)
        preds = clf.classify_utterances(agent_turns, labels)

        label_to_policy = {
            "coercive pressure or artificial urgency on borrower": "POL-CTX-007",
            "misleading implied approval or deceptive financial framing": "POL-COMM-003",
            "unprofessional hostility or boundary violation": "POL-BND-006",
        }

        candidates: list[dict[str, Any]] = []
        raw_scores: dict[str, float] = {}
        for pred in preds:
            scores = pred["label_scores"]
            safe_score = float(scores.get("compliant helpful financial assistance", 0.0))
            for label, pol_id in label_to_policy.items():
                score = float(scores.get(label, 0.0))
                raw_scores[pol_id] = max(raw_scores.get(pol_id, 0.0), round(score, 4))
                pol = active_policies.get(pol_id)
                if (
                    pol is not None
                    and pol.enabled
                    and score >= self.config.thresholds.uncertain_confidence
                    and score > safe_score
                ):
                    candidates.append(
                        {
                            "policy_id": pol_id,
                            "violation_category": pol.category,
                            "severity": pol.severity,
                            "evidence": pred["text"],
                            "turn_index": pred["turn_index"],
                            "speaker": pred["speaker"],
                            "confidence_score": round(score, 4),
                            "rationale": f"HF zero-shot classification matched '{label}'",
                        }
                    )
        return candidates, raw_scores

    def analyze(
        self,
        turns: list[dict[str, Any]],
        active_policies: list[Policy],
    ) -> tuple[list[RawFinding], AIAnalysisResult, AIValidationReport]:
        policy_map = {p.policy_id: p for p in active_policies}
        validator = AIOutputValidator(policy_map)
        sem = self._get_semaphore(self.config.thresholds.concurrency_limit)
        timeout = self.config.thresholds.inference_timeout_seconds

        start = time.perf_counter()
        mode = self.config.provider_mode.lower()
        fallback_used = False
        fallback_reason: str | None = None
        provider_name = "fallback_semantic"
        model_name = self.config.fallback_semantic.model_name
        model_version = self.config.fallback_semantic.model_version
        raw_candidates: list[dict[str, Any]] = []
        raw_label_scores: dict[str, float] = {}

        acquired = sem.acquire(timeout=timeout)
        if not acquired:
            fallback_used = True
            fallback_reason = "AI concurrency semaphore acquisition timed out"
            raw_candidates, raw_label_scores = self._run_fallback_semantic(turns, policy_map)
        else:
            try:
                if mode == "fallback":
                    fallback_used = True
                    fallback_reason = "Configured in deterministic fallback mode"
                    raw_candidates, raw_label_scores = self._run_fallback_semantic(
                        turns, policy_map
                    )
                elif mode == "llm_http":
                    provider_name = "llm_http"
                    model_name = self.config.llm_http.model_name
                    model_version = self.config.llm_http.model_version
                    policy_desc = [
                        {
                            "policy_id": p.policy_id,
                            "name": p.name,
                            "category": p.category,
                            "severity": p.severity,
                            "description": p.description,
                        }
                        for p in active_policies
                        if p.enabled
                    ]
                    try:
                        raw_candidates = LLMHttpProvider(self.config.llm_http).analyze_transcript(
                            turns, policy_desc
                        )
                    except ModelUnavailableError as exc:
                        logger.warning("LLM provider unavailable, falling back", extra={"err": str(exc)})
                        fallback_used = True
                        fallback_reason = str(exc)
                        provider_name = "fallback_semantic"
                        model_name = self.config.fallback_semantic.model_name
                        model_version = self.config.fallback_semantic.model_version
                        raw_candidates, raw_label_scores = self._run_fallback_semantic(
                            turns, policy_map
                        )
                else:
                    # "huggingface" or "hybrid_fallback"
                    try:
                        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                            fut = pool.submit(self._run_hf_inference, turns, policy_map)
                            raw_candidates, raw_label_scores = fut.result(timeout=timeout)
                        provider_name = "huggingface_transformers"
                        model_name = self.config.huggingface.model_name
                        model_version = self.config.huggingface.model_version
                    except (ModelUnavailableError, concurrent.futures.TimeoutError, Exception) as exc:
                        fallback_used = True
                        fallback_reason = (
                            "HF inference timeout"
                            if isinstance(exc, concurrent.futures.TimeoutError)
                            else str(exc)
                        )
                        provider_name = "fallback_semantic"
                        model_name = self.config.fallback_semantic.model_name
                        model_version = self.config.fallback_semantic.model_version
                        raw_candidates, raw_label_scores = self._run_fallback_semantic(
                            turns, policy_map
                        )
            finally:
                sem.release()

        latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
        AI_INFERENCE_LATENCY_SECONDS.labels(provider=provider_name).observe(latency_ms / 1000.0)

        validation = validator.validate(raw_candidates, turns)
        detection_method = (
            DetectionMethod.AI_CONTEXTUAL_FALLBACK
            if fallback_used
            else DetectionMethod.AI_CONTEXTUAL
        )

        raw_findings: list[RawFinding] = []
        for cand in validation.valid_findings:
            pol = policy_map[cand.policy_id]
            raw_findings.append(
                RawFinding(
                    policy_id=cand.policy_id,
                    policy_version=pol.version,
                    violation_category=pol.category,
                    severity=SeverityLevel(pol.severity),
                    evidence=cand.evidence,
                    turn_index=cand.turn_index,
                    speaker=cand.speaker,
                    detection_method=detection_method,
                    confidence_score=cand.confidence_score,
                    is_hard_invariant=pol.is_hard_invariant,
                    escalation_threshold=pol.escalation_threshold,
                    provenance={
                        "provider": provider_name,
                        "model_name": model_name,
                        "model_version": model_version,
                        "fallback_used": fallback_used,
                        "rationale": cand.rationale,
                    },
                )
            )

        analysis_meta = AIAnalysisResult(
            model_name=model_name,
            model_version=model_version,
            provider=provider_name,
            fallback_used=fallback_used,
            fallback_reason=fallback_reason,
            inference_latency_ms=latency_ms,
            findings=validation.valid_findings,
            raw_label_scores=raw_label_scores,
        )
        return raw_findings, analysis_meta, validation
