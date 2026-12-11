"""Verify the webhooks MapSocket sends.

Each delivery is a ``POST`` with a JSON body and two headers::

    mapsocket-event: user.entered_geofence
    mapsocket-signature: t=1765432100,v1=5f2b…

``v1`` is ``hex(HMAC-SHA256(webhook_secret, f"{t}.{raw_body}"))``. Verify against the *raw* request body, before
any JSON parsing, or the bytes won't match.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import List, Optional, Tuple, Union, cast

from ._errors import WebhookVerificationError
from .types import WebhookEvent

__all__ = [
    "DEFAULT_TOLERANCE_SECONDS",
    "EVENT_HEADER",
    "SIGNATURE_HEADER",
    "WebhookVerificationError",
    "compute_signature",
    "verify_webhook",
]

SIGNATURE_HEADER = "mapsocket-signature"
EVENT_HEADER = "mapsocket-event"
DEFAULT_TOLERANCE_SECONDS = 300


def _to_bytes(value: Union[bytes, bytearray, memoryview, str]) -> bytes:
    if isinstance(value, str):
        return value.encode("utf-8")
    return bytes(value)


def compute_signature(secret: str, timestamp: int, raw_body: Union[bytes, str]) -> str:
    """The hex ``v1`` value MapSocket sends for ``raw_body`` at ``timestamp``. Handy for tests."""
    message = str(int(timestamp)).encode("ascii") + b"." + _to_bytes(raw_body)
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def _parse_header(header: str) -> Tuple[Optional[int], List[str]]:
    timestamp: Optional[int] = None
    signatures: List[str] = []
    for part in header.split(","):
        key, sep, value = part.strip().partition("=")
        if not sep:
            continue
        key, value = key.strip(), value.strip()
        if key == "t":
            try:
                timestamp = int(value)
            except ValueError:
                return None, []
        elif key == "v1" and value:
            signatures.append(value.lower())
    return timestamp, signatures


def verify_webhook(
    raw_body: Union[bytes, bytearray, memoryview, str],
    signature_header: Optional[str],
    secret: str,
    tolerance_seconds: Optional[float] = DEFAULT_TOLERANCE_SECONDS,
) -> WebhookEvent:
    """Check a webhook's signature and return the parsed event.

    Args:
        raw_body: The request body exactly as received (bytes preferred; a ``str`` is encoded as UTF-8).
        signature_header: The ``mapsocket-signature`` header value.
        secret: The webhook's signing secret, from the MapSocket dashboard.
        tolerance_seconds: Reject deliveries whose timestamp is further than this from now (replay protection).
            ``None`` or ``0`` disables the check.

    Raises:
        WebhookVerificationError: ``invalid_signature_header`` (missing/malformed), ``invalid_signature``
            (doesn't match: wrong secret or altered body), ``signature_expired`` (outside the tolerance) or
            ``invalid_payload`` (signature fine but the body isn't a JSON object).
    """
    if not secret:
        raise WebhookVerificationError("invalid_signature", "No webhook secret given.")
    if not signature_header:
        raise WebhookVerificationError("invalid_signature_header", "Missing mapsocket-signature header.")
    timestamp, signatures = _parse_header(signature_header)
    if timestamp is None or not signatures:
        raise WebhookVerificationError(
            "invalid_signature_header", "The mapsocket-signature header must look like t=<seconds>,v1=<hex>."
        )

    body = _to_bytes(raw_body)
    expected = compute_signature(secret, timestamp, body)
    if not any(hmac.compare_digest(expected, sig) for sig in signatures):
        raise WebhookVerificationError("invalid_signature", "The webhook signature doesn't match the body.")

    if tolerance_seconds:
        age = abs(time.time() - timestamp)
        if age > tolerance_seconds:
            raise WebhookVerificationError(
                "signature_expired",
                f"The webhook timestamp is {int(age)}s from now, more than the {int(tolerance_seconds)}s allowed.",
            )

    try:
        event = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise WebhookVerificationError("invalid_payload", "The webhook body isn't valid JSON.") from exc
    if not isinstance(event, dict):
        raise WebhookVerificationError("invalid_payload", "The webhook body isn't a JSON object.")
    return cast(WebhookEvent, event)
