import logging
import re
import sys

from pythonjsonlogger import jsonlogger

_PII_PATTERNS = [
    (re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"), "[REDACTED_CARD]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), "[REDACTED_PAN]"),
    (re.compile(r"\b(?:\+?\d{1,3}[-\s]?)?\d{10}\b"), "[REDACTED_PHONE]"),
]


def redact_sensitive_text(text: str) -> str:
    masked = text
    for pattern, replacement in _PII_PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked


class PIISafeJsonFormatter(jsonlogger.JsonFormatter):
    def __init__(self, *args, redact_pii: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self.redact_pii = redact_pii

    def process_log_record(self, log_record: dict) -> dict:
        if self.redact_pii:
            for k, v in list(log_record.items()):
                if isinstance(v, str):
                    log_record[k] = redact_sensitive_text(v)
        return super().process_log_record(log_record)


def configure_logging(level: str = "INFO", redact_pii: bool = True) -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    handler = logging.StreamHandler(sys.stdout)
    formatter = PIISafeJsonFormatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s",
        redact_pii=redact_pii,
    )
    handler.setFormatter(formatter)

    root.handlers.clear()
    root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
