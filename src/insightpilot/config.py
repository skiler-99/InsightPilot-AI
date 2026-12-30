"""Opt-in configuration for the InsightPilot logging namespace."""

import logging
import os

_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def configure_logging() -> None:
    """Set the package log level, leaving output handlers to the host application."""
    level = os.getenv("INSIGHTPILOT_LOG_LEVEL", "").strip().upper() or "INFO"
    if level not in _LEVELS:
        # Never echo an environment value, even when the caller misconfigures it.
        raise ValueError("Invalid INSIGHTPILOT_LOG_LEVEL")
    logging.getLogger("insightpilot").setLevel(level)
