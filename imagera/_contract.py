"""GENERATED FILE — do not edit. What the Imagera API looks like on the wire."""

from typing import Final

#: Errors are RFC 9457 problem documents; branch on ``code``.
PROBLEM_CONTENT_TYPE: Final = "application/problem+json"

#: The version this client reports in its User-Agent.
SDK_VERSION: Final = "0.1.1"

CONTRACT: Final = {
    "base_url": "https://api.imagera.ai",
    "auth": {
        "header": "Authorization",
        # What this client sends. The API also accepts "Bearer".
        "scheme": "Key",
        "env_var": "IMAGERA_API_KEY",
    },
    "endpoints": {
        "list_models": "/v1/models",
        "get_model": "/v1/models/{model}",
        "quote": "/v1/pricing/quote",
        "estimate": "/v1/estimate/{model}",
        "account": "/v1/account",
        "usage": "/v1/usage",
        "requests": "/v1/requests",
        "create_file": "/v1/files",
        "create_key": "/v1/keys",
        "submit": "/v1/queue/{model}",
        "status": "/v1/queue/requests/{id}/status",
        "result": "/v1/queue/requests/{id}",
        "cancel": "/v1/queue/requests/{id}/cancel",
        "webhook_endpoints": "/v1/webhooks/endpoints",
        "webhook_endpoint": "/v1/webhooks/endpoints/{id}",
        "webhook_endpoint_rotate": "/v1/webhooks/endpoints/{id}/rotate",
    },
    "webhooks": {
        # Names the address one request sends its events to: a page on the site of one of your endpoints.
        "url_param": "imagera_webhook_url",
        "signature_scheme": "v1",
        "tolerance_seconds": 300,
        # Canonical spelling: the lookup helper is case-insensitive.
        "headers": {
            "id": "Imagera-Webhook-Id",
            "timestamp": "Imagera-Webhook-Timestamp",
            "signature": "Imagera-Webhook-Signature",
            "attempt": "Imagera-Webhook-Attempt",
            "event_type": "Imagera-Webhook-Event-Type",
            "version": "Imagera-Webhook-Version",
        },
        # Standard Webhooks headers, sent beside the Imagera ones (verify_standard_webhook_signature).
        "standard_headers": {
            "id": "webhook-id",
            "timestamp": "webhook-timestamp",
            "signature": "webhook-signature",
        },
    },
}

QUEUE_STATUSES: Final = (
    "IN_QUEUE",
    "IN_PROGRESS",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
)

#: The top-level array key finished media arrives under, by output type.
OUTPUT_KEYS: Final = (
    "audio",
    "files",
    "images",
    "videos",
)

#: Every error code the API can return. Additive by policy.
API_ERROR_CODES: Final = (
    "cannot_cancel",
    "concurrency_limit_reached",
    "content_policy",
    "credit_cap_exceeded",
    "forbidden_scope",
    "idempotency_conflict",
    "idempotency_key_required",
    "insufficient_balance",
    "insufficient_credits",
    "internal_error",
    "invalid_request",
    "key_limit_reached",
    "limit_request_pending",
    "malformed_body",
    "method_not_allowed",
    "model_not_found",
    "model_retired",
    "not_found",
    "not_implemented",
    "plan_required",
    "price_unavailable",
    "project_limit_reached",
    "provider_error",
    "rate_limit_exceeded",
    "request_cancelled",
    "request_not_found",
    "request_not_ready",
    "spend_limit_exceeded",
    "unauthorized",
    "unpriced_steps",
    "unsupported_parameter",
    "wallet_unavailable",
    "webhook_not_configured",
    "workflow_changed",
    "workflow_not_runnable",
)


def is_terminal(status: str) -> bool:
    """True when this request will not change state again."""
    return status in ("COMPLETED", "FAILED", "CANCELLED")
