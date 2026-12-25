"""Completion webhook verification."""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, List, Mapping, Optional, Sequence, Union

from .contract import CONTRACT


def _usable_secrets(secrets: Any) -> List[str]:
    """Return non-empty string secrets, skipping empty or non-string entries."""
    if isinstance(secrets, str):
        return [secrets] if secrets else []
    if secrets is None or isinstance(secrets, (bytes, bytearray)):
        return []
    try:
        items = list(secrets)
    except TypeError:
        return []
    return [secret for secret in items if isinstance(secret, str) and secret]


def _header(headers: Mapping[str, Any], name: str) -> Optional[str]:
    """Case-insensitive lookup that works for a dict, a WSGI environ-style map, or Django."""
    value = headers.get(name)
    if value is None:
        lowered = name.lower()
        for key, candidate in headers.items():
            if isinstance(key, str) and key.lower() == lowered:
                value = candidate
                break
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    return value if isinstance(value, str) else None


def verify_webhook_signature(
    raw_body: Union[bytes, bytearray, str],
    headers: Mapping[str, Any],
    secrets: Union[str, Sequence[str]],
    tolerance_seconds: Optional[int] = None,
    now: Optional[int] = None,
) -> bool:
    """True when this delivery is authentic, fresh and unmodified.

    ``raw_body`` must be the RAW REQUEST BYTES. Re-serialising a parsed dict
    changes key order and whitespace, so the body hash never reproduces and
    every delivery looks forged. In Flask that is ``request.get_data()``, not
    ``request.json``; in Django, ``request.body``.

    The signed string is::

        v1 LF event_id LF timestamp LF sha256_hex(raw_body)

    so the signature proves the sender AND the exact bytes. The header can carry
    SEVERAL signatures during a secret rotation — pass both secrets during the
    overlap window and either is accepted.

    Returns ``False`` for every failure mode rather than raising, so a handler
    can answer 401 in one branch. It never reveals WHICH check failed; that
    distinction is only useful to someone probing the endpoint.
    """
    config = CONTRACT["webhooks"]
    names = config["headers"]
    scheme = config["signature_scheme"]

    event_id = _header(headers, names["id"])
    timestamp = _header(headers, names["timestamp"])
    signature_header = _header(headers, names["signature"])
    if not (event_id and timestamp and signature_header):
        return False

    try:
        sent_at = int(timestamp)
    except ValueError:
        return False

    # Replay bound. Without it a captured delivery is valid forever.
    current = int(time.time()) if now is None else now
    tolerance = config["tolerance_seconds"] if tolerance_seconds is None else tolerance_seconds
    if abs(current - sent_at) > tolerance:
        return False

    body = raw_body.encode("utf-8") if isinstance(raw_body, str) else bytes(raw_body)
    body_hash = hashlib.sha256(body).hexdigest()
    signed = f"{scheme}\n{event_id}\n{timestamp}\n{body_hash}".encode("utf-8")

    prefix = f"{scheme}="
    candidates = [
        part[len(prefix) :] for part in signature_header.split() if part.startswith(prefix)
    ]
    if not candidates:
        return False

    secret_list = _usable_secrets(secrets)
    if not secret_list:
        return False
    matched = False
    for secret in secret_list:
        expected = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
        for candidate in candidates:
            # compare_digest, never `==`: equality on a signature leaks through
            # timing how many leading characters an attacker got right.
            # Every candidate is compared even after a match, so the number of
            # comparisons does not depend on which signature was the right one.
            if hmac.compare_digest(candidate, expected):
                matched = True
    return matched


def verify_standard_webhook_signature(
    raw_body: Union[bytes, bytearray, str],
    headers: Mapping[str, Any],
    secrets: Union[str, Sequence[str]],
    tolerance_seconds: Optional[int] = None,
    now: Optional[int] = None,
) -> bool:
    """True when this delivery's Standard Webhooks headers are authentic, fresh and unmodified.

    Every delivery also carries ``webhook-id``, ``webhook-timestamp`` and ``webhook-signature``
    (https://www.standardwebhooks.com), checked here exactly as the official ``standardwebhooks``
    library checks them, with the same ``whsec_`` secret. Use this or
    :func:`verify_webhook_signature`, whichever your stack already speaks.

    The key is the base64 decoding of the secret after ``whsec_``; the signed content is
    ``id.timestamp.raw_body``; each ``v1,<base64>`` entry is one live secret's signature.
    """
    import base64
    import binascii

    config = CONTRACT["webhooks"]
    names = config["standard_headers"]
    msg_id = _header(headers, names["id"])
    timestamp = _header(headers, names["timestamp"])
    signature_header = _header(headers, names["signature"])
    if not (msg_id and timestamp and signature_header):
        return False
    try:
        sent_at = int(timestamp)
    except ValueError:
        return False
    current = int(time.time()) if now is None else now
    tolerance = config["tolerance_seconds"] if tolerance_seconds is None else tolerance_seconds
    if abs(current - sent_at) > tolerance:
        return False

    candidates = [part[3:] for part in signature_header.split(" ") if part.startswith("v1,")]
    if not candidates:
        return False
    body = raw_body.encode("utf-8") if isinstance(raw_body, str) else bytes(raw_body)
    content = f"{msg_id}.{timestamp}.".encode("utf-8") + body

    secret_list = _usable_secrets(secrets)
    if not secret_list:
        return False
    for secret in secret_list:
        encoded = secret[len("whsec_"):] if secret.startswith("whsec_") else secret
        if not encoded:
            continue
        try:
            key = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError):
            continue
        if not key:
            continue
        expected = base64.b64encode(hmac.new(key, content, hashlib.sha256).digest()).decode("ascii")
        matched = False
        for candidate in candidates:
            if hmac.compare_digest(candidate, expected):
                matched = True
        if matched:
            return True
    return False
