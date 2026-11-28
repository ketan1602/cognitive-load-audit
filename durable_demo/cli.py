"""Shared CLI plumbing. Failures print the error type and, for the demo's own errors, a message
that has been checked to carry no address or credential. Logs go to stderr as JSON."""

import logging
import sys
from collections.abc import Callable

import structlog

from .errors import DemoError

_SAFE = (DemoError, RuntimeError, ValueError, LookupError)
_SUSPECT = ("://", "password", "@")


def configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(sys.stderr),
    )


def _describe(exc: Exception) -> str:
    text = str(exc)
    if isinstance(exc, _SAFE) and not any(s in text.lower() for s in _SUSPECT):
        return f"{type(exc).__name__}: {text}"
    return type(exc).__name__  # database and network errors can name a host: type only


def run_cli(main: Callable[[], int | None]) -> None:
    configure_logging()
    try:
        code = main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - the one place a CLI turns a failure into an exit code
        sys.stderr.write(f"error: {_describe(exc)}\n")
        raise SystemExit(1) from None
    raise SystemExit(code or 0)
