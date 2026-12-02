import json
import logging
import sys

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging_config import HANDLER_MARK, JSONFormatter, configure_logging


@pytest.fixture
def restore_root_logger():
    root = logging.getLogger()
    level, handlers = root.level, list(root.handlers)
    yield root
    root.setLevel(level)
    root.handlers[:] = handlers


def _record(message: str, exc_info=None, **extra) -> logging.LogRecord:
    record = logging.LogRecord(
        "documind.test", logging.WARNING, __file__, 10, message, (), exc_info
    )
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_formatter_writes_one_json_object_per_record():
    line = JSONFormatter().format(_record("saved document"))

    payload = json.loads(line)
    assert payload["message"] == "saved document"
    assert payload["level"] == "WARNING"
    assert payload["logger"] == "documind.test"
    assert "timestamp" in payload
    assert "\n" not in line


def test_formatter_promotes_extra_fields_to_top_level():
    payload = json.loads(JSONFormatter().format(_record("saved", document_id=7, tenant="acme")))

    assert payload["document_id"] == 7
    assert payload["tenant"] == "acme"
    assert "args" not in payload
    assert "pathname" not in payload


def test_formatter_includes_exception_traceback():
    try:
        raise ValueError("boom")
    except ValueError:
        exc_info = sys.exc_info()

    payload = json.loads(JSONFormatter().format(_record("failed", exc_info=exc_info)))

    assert "ValueError: boom" in payload["exception"]


def test_formatter_serialises_non_json_values():
    payload = json.loads(JSONFormatter().format(_record("ok", path=object())))

    assert payload["path"].startswith("<object object")


def test_settings_log_level_defaults_to_info(monkeypatch):
    monkeypatch.delenv("DOCUMIND_LOG_LEVEL", raising=False)

    assert Settings(_env_file=None).log_level == "INFO"


def test_settings_log_level_is_case_insensitive(monkeypatch):
    monkeypatch.setenv("DOCUMIND_LOG_LEVEL", "debug")

    assert Settings(_env_file=None).log_level == "DEBUG"


def test_settings_rejects_unknown_log_level(monkeypatch):
    monkeypatch.setenv("DOCUMIND_LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_configure_logging_sets_level_and_installs_json_handler(restore_root_logger):
    configure_logging(Settings(_env_file=None, log_level="WARNING"))

    assert restore_root_logger.level == logging.WARNING
    marked = [h for h in restore_root_logger.handlers if getattr(h, HANDLER_MARK, False)]
    assert len(marked) == 1
    assert isinstance(marked[0].formatter, JSONFormatter)


def test_configure_logging_is_idempotent_and_keeps_foreign_handlers(restore_root_logger):
    foreign = logging.NullHandler()
    restore_root_logger.addHandler(foreign)

    configure_logging(Settings(_env_file=None))
    configure_logging(Settings(_env_file=None, log_level="ERROR"))

    marked = [h for h in restore_root_logger.handlers if getattr(h, HANDLER_MARK, False)]
    assert len(marked) == 1
    assert foreign in restore_root_logger.handlers
    assert restore_root_logger.level == logging.ERROR


def test_app_startup_applies_configured_log_level(restore_root_logger, monkeypatch):
    from app.core.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("DOCUMIND_LOG_LEVEL", "CRITICAL")
    get_settings.cache_clear()
    try:
        create_app()
        assert restore_root_logger.level == logging.CRITICAL
    finally:
        get_settings.cache_clear()
