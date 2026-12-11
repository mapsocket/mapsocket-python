from __future__ import annotations

from typing import Optional

__all__ = ["MapSocketError", "WebhookVerificationError"]


class MapSocketError(Exception):
    """The one error type the SDK raises for failed API calls.

    Attributes:
        status: HTTP status of the response. ``0`` when no response arrived (network error or timeout).
        code: The API's machine-readable code, e.g. ``invalid_input``, ``invalid_key``, ``plan_limit``,
            ``secret_key_required``, ``not_found``, ``rate_limited``, ``monthly_quota_exceeded``.
            The SDK uses ``network_error`` and ``timeout`` when no response arrived.
        message: Human-readable explanation from the API.
        retry_after: Seconds to wait before retrying, from the ``Retry-After`` header, if the API sent one.
    """

    status: int
    code: str
    message: str
    retry_after: Optional[float]

    def __init__(self, status: int, code: str, message: str, retry_after: Optional[float] = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after

    def __str__(self) -> str:
        prefix = f"{self.status} {self.code}" if self.status else self.code
        return f"{prefix}: {self.message}"

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(status={self.status!r}, code={self.code!r}, "
            f"message={self.message!r}, retry_after={self.retry_after!r})"
        )


class WebhookVerificationError(MapSocketError):
    """Raised by :func:`mapsocket.webhooks.verify_webhook` for a missing, malformed, wrong or expired signature.

    ``status`` is 400, the status your endpoint should answer with. ``code`` is one of
    ``invalid_signature_header``, ``invalid_signature``, ``signature_expired`` or ``invalid_payload``.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(400, code, message)
