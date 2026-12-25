"""The two exceptions this package raises."""

from __future__ import annotations

import json
import urllib.error
from typing import Any, Dict, List, Optional

from .contract import PROBLEM_CONTENT_TYPE

JSONObject = Dict[str, Any]


class ImageraAPIError(Exception):
    """A refusal from the API.

    ``code`` is the field to branch on — that is why it exists. ``detail`` is
    human copy and may be rephrased; ``problem`` carries every machine extension
    the gateway attached (``credits_available``, ``max_parallel``, ``tier_key``)
    so nothing is lost by catching this instead of reading the body.
    """

    def __init__(self, problem: JSONObject, retry_after_seconds: Optional[int] = None) -> None:
        detail = problem.get("detail") or problem.get("title") or "Request failed"
        super().__init__(detail)
        self.status: int = int(problem.get("status") or 0)
        self.code: str = str(problem.get("code") or "")
        self.detail: str = str(detail)
        self.problem: JSONObject = problem
        self.retry_after_seconds = retry_after_seconds
        self.request_id: Optional[str] = problem.get("request_id")

    @property
    def validation_errors(self) -> List[JSONObject]:
        """Per-parameter failures, when the refusal was a 422.

        ``detail`` on a validation refusal is the fixed sentence "One or more
        parameters were rejected." and names nothing. Everything actionable is
        in the ``errors`` extension:
        ``[{"path": "/prompt", "rule": "required", "message": "..."}]``.
        """
        errors = self.problem.get("errors")
        return list(errors) if isinstance(errors, list) else []

    @property
    def retryable(self) -> bool:
        """True when repeating the identical request can plausibly succeed.

        The API says so itself (``retryable``). The status decides only for an
        answer that did not come from the API, such as a proxy's own 502.
        """
        said = self.problem.get("retryable")
        if isinstance(said, bool):
            return said
        return (
            self.status == 429
            or (self.status >= 500 and self.status != 501)
            or self.code in ("concurrency_limit_reached", "rate_limit_exceeded")
        )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ImageraAPIError(status={self.status}, code={self.code!r})"


class ImageraTimeoutError(Exception):
    """``subscribe`` or ``queue.wait`` gave up waiting. The generation may still be running."""

    def __init__(self, message: str, request_id: str) -> None:
        super().__init__(message)
        self.request_id = request_id


def _parse_retry_after(headers: Any) -> Optional[int]:
    """Parse an integer ``Retry-After`` header from a mapping or ``HTTPMessage``."""
    if headers is None:
        return None
    retry_after = headers.get("Retry-After")
    if retry_after is None:
        retry_after = headers.get("retry-after")
    if retry_after is None and hasattr(headers, "items"):
        for key, value in headers.items():
            if isinstance(key, str) and key.lower() == "retry-after":
                retry_after = value
                break
    try:
        return int(retry_after) if retry_after is not None else None
    except (TypeError, ValueError):
        return None


def _problem_from_http_error(error: urllib.error.HTTPError) -> ImageraAPIError:
    """Turn a non-2xx into an ``ImageraAPIError``.

    A body that is not problem+json is still wrapped rather than raised raw: a
    proxy can return HTML on a 502, and a client that raises ``JSONDecodeError``
    has hidden the real failure.
    """
    raw = error.read()
    retry_after_seconds = _parse_retry_after(error.headers)

    content_type = (error.headers.get("Content-Type") or "") if error.headers else ""
    if PROBLEM_CONTENT_TYPE in content_type or "json" in content_type:
        try:
            parsed = json.loads(raw.decode("utf-8"))
            if isinstance(parsed, dict) and isinstance(parsed.get("code"), str):
                parsed.setdefault("status", error.code)
                parsed.setdefault("title", error.reason)
                return ImageraAPIError(parsed, retry_after_seconds)
        except (ValueError, UnicodeDecodeError):
            pass

    return ImageraAPIError(
        {
            "type": "",
            "title": str(error.reason),
            "status": error.code,
            "code": "internal_error" if error.code >= 500 else "invalid_request",
            "detail": raw.decode("utf-8", "replace")[:500] or f"The API returned {error.code}.",
        },
        retry_after_seconds,
    )
