"""Run deterministic synthetic acceptance cases in a dedicated offline process."""

import logging
import os
import socket
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

from .synthetic_v1 import CASES, MARKER, VERSION


def evaluate_suite(cases=CASES):
    results = []
    totals = {}
    log = StringIO()
    handler = logging.StreamHandler(log)
    logger = logging.getLogger()

    def record(group, name, want, got, reason=None):
        passed = type(got) is type(want) and got == want and reason is None
        # No exception text, prompts or unexpected response strings in diagnostics.
        actual = got if passed or type(got) in (bool, int) else "redacted mismatch"
        results.append(
            dict(
                group=group,
                case=name,
                expected=want,
                actual=actual,
                passed=passed,
                failure=None
                if passed
                else (
                    reason
                    or "Unexpected result. Check the named synthetic requirement."
                ),
            )
        )
        counts = totals.setdefault(group, dict(passed=0, total=0))
        counts["total"] += 1
        counts["passed"] += int(passed)

    attempts = []

    def denied(*args, **kwargs):
        attempts.append(True)
        raise RuntimeError("Network disabled for evaluation")

    with (
        redirect_stderr(log),
        redirect_stdout(log),
        patch.dict(
            os.environ, {"GEMINI_API_KEY": MARKER, "INSIGHTPILOT_LOCAL_ONLY": "1"}
        ),
        patch.object(socket.socket, "connect", denied),
        patch.object(socket.socket, "connect_ex", denied),
        patch.object(socket, "getaddrinfo", denied),
    ):
        logger.addHandler(handler)
        try:
            for group, run, expected in cases:
                try:
                    measured = run()
                except Exception:
                    # A failed group is counted in full. Continue independent checks.
                    for name, want in expected.items():
                        record(
                            group,
                            name,
                            want,
                            None,
                            "Synthetic group raised an error. Run the corresponding pytest tests.",
                        )
                else:
                    for name, want in expected.items():
                        record(group, name, want, measured.get(name))
        finally:
            logger.removeHandler(handler)
    record("isolation", "network_attempts", 0, len(attempts))
    record("isolation", "marker_free_logs", True, MARKER not in log.getvalue())
    return dict(
        version=VERSION,
        total=len(results),
        passed=sum(r["passed"] for r in results),
        groups=totals,
        cases=results,
    )
