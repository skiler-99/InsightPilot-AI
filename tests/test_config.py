"""Check package logging without changing the test runner's logging policy."""

import logging

import pytest

from insightpilot.config import configure_logging


@pytest.fixture
def package_logger():
    logger = logging.getLogger("insightpilot")
    original_level = logger.level
    try:
        yield logger
    finally:
        logger.setLevel(original_level)


@pytest.mark.parametrize(
    ("setting", "expected"),
    [
        (None, logging.INFO),
        (" ", logging.INFO),
        (" debug ", logging.DEBUG),
        ("WARNING", logging.WARNING),
        ("error", logging.ERROR),
        ("critical", logging.CRITICAL),
    ],
)
def test_configure_package_only(monkeypatch, package_logger, setting, expected):
    if setting is None:
        monkeypatch.delenv("INSIGHTPILOT_LOG_LEVEL", raising=False)
    else:
        monkeypatch.setenv("INSIGHTPILOT_LOG_LEVEL", setting)
    root = logging.getLogger()
    before = (root.level, root.handlers.copy(), package_logger.handlers.copy())
    configure_logging()
    configure_logging()
    assert package_logger.level == expected
    assert (root.level, root.handlers, package_logger.handlers) == before


def test_invalid_setting_is_private_and_preserves_level(
    monkeypatch, package_logger, caplog
):
    marker = "private-test-marker"
    monkeypatch.setenv("INSIGHTPILOT_LOG_LEVEL", marker)
    with caplog.at_level(logging.DEBUG, logger="insightpilot"):
        with pytest.raises(ValueError, match="INSIGHTPILOT_LOG_LEVEL") as error:
            configure_logging()
        assert package_logger.level == logging.DEBUG
    assert marker not in str(error.value).lower()
    assert marker not in caplog.text.lower()
