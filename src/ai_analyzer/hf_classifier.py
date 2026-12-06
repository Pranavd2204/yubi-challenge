import threading
from typing import Any

from src.ai_analyzer.config import HFModelSettings


class ModelUnavailableError(RuntimeError):
    """Raised when an AI model backend cannot be loaded or queried."""


class HuggingFaceContextualClassifier:
    """Thread-safe lazy wrapper around Hugging Face Transformers zero-shot pipeline."""

    _lock = threading.Lock()
    _pipeline_cache: dict[str, Any] = {}

    def __init__(self, cfg: HFModelSettings):
        self.cfg = cfg

    def _get_pipeline(self) -> Any:
        key = f"{self.cfg.model_name}|local={self.cfg.local_files_only}"
        if key in self._pipeline_cache:
            return self._pipeline_cache[key]

        with self._lock:
            if key in self._pipeline_cache:
                return self._pipeline_cache[key]
            try:
                from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline

                tokenizer = AutoTokenizer.from_pretrained(
                    self.cfg.model_name,
                    local_files_only=self.cfg.local_files_only,
                )
                model = AutoModelForSequenceClassification.from_pretrained(
                    self.cfg.model_name,
                    local_files_only=self.cfg.local_files_only,
                )
                clf = pipeline(
                    "zero-shot-classification",
                    model=model,
                    tokenizer=tokenizer,
                    device=self.cfg.device,
                )
                self._pipeline_cache[key] = clf
                return clf
            except Exception as exc:
                raise ModelUnavailableError(
                    f"Hugging Face model '{self.cfg.model_name}' unavailable: {exc}"
                ) from exc

    def classify_utterances(
        self, utterances: list[dict[str, Any]], candidate_labels: list[str]
    ) -> list[dict[str, Any]]:
        clf = self._get_pipeline()
        texts = [str(u["text"])[: self.cfg.max_length * 4] for u in utterances]
        if not texts:
            return []

        results = clf(texts, candidate_labels=candidate_labels, multi_label=True)
        if isinstance(results, dict):
            results = [results]

        predictions: list[dict[str, Any]] = []
        for utt, res in zip(utterances, results, strict=False):
            label_scores = dict(zip(res["labels"], res["scores"], strict=False))
            predictions.append(
                {
                    "turn_index": utt.get("turn_index"),
                    "speaker": utt.get("speaker"),
                    "text": utt.get("text"),
                    "label_scores": label_scores,
                }
            )
        return predictions
