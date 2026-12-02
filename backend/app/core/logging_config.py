"""Structured JSON logging for the root logger, configured from ``DOCUMIND_LOG_LEVEL``.

Every record is written to stderr as one JSON object per line. Keyword arguments passed via
``extra=...`` become top-level fields, so ``logger.info("saved", extra={"document_id": 7})``
produces ``{"message": "saved", "document_id": 7, ...}``.
"""

import json
import logging
from datetime import UTC, datetime

from app.core.config import Settings

HANDLER_MARK = "_documind_json_handler"
_STANDARD_ATTRS = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime"}


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                payload[key] = value
        return json.dumps(payload, default=str)


def configure_logging(settings: Settings) -> None:
    """Install a single JSON stream handler on the root logger at ``settings.log_level``.

    Safe to call repeatedly (for example once per app instance): handlers installed by an
    earlier call are replaced, and handlers added by anyone else are left alone.
    """
    root = logging.getLogger()
    root.setLevel(settings.log_level)
    for handler in list(root.handlers):
        if getattr(handler, HANDLER_MARK, False):
            root.removeHandler(handler)
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    setattr(handler, HANDLER_MARK, True)
    root.addHandler(handler)
