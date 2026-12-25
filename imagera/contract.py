"""The addresses, codes and version this client is built on."""

from ._contract import (  # noqa: F401
    API_ERROR_CODES,
    CONTRACT,
    OUTPUT_KEYS,
    PROBLEM_CONTENT_TYPE,
    QUEUE_STATUSES,
    SDK_VERSION,
    is_terminal,
)

__all__ = [
    "API_ERROR_CODES",
    "CONTRACT",
    "OUTPUT_KEYS",
    "PROBLEM_CONTENT_TYPE",
    "QUEUE_STATUSES",
    "SDK_VERSION",
    "is_terminal",
]
