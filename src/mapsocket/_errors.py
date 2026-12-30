from __future__ import annotations

import enum
from typing import Optional, Union

__all__ = ["ErrorCode", "MapSocketError", "WebhookVerificationError"]


class ErrorCode(str, enum.Enum):
    """Known values of :attr:`MapSocketError.code`. The list isn't exhaustive: compare with ``==`` and expect others::

    except MapSocketError as err:
        if err.code == ErrorCode.WORKER_UNAVAILABLE: ...
    """

    INVALID_REQUEST = "invalid_request"
    """Refused by the SDK before anything was sent (or a 400 for a request the API couldn't use)."""
    INVALID_INPUT = "invalid_input"
    BAD_REQUEST = "bad_request"
    INVALID_KEY = "invalid_key"
    PLAN_LIMIT = "plan_limit"
    SECRET_KEY_REQUIRED = "secret_key_required"
    ORIGIN_NOT_ALLOWED = "origin_not_allowed"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    """409: the name is taken (``tilesets.create``)."""
    RATE_LIMITED = "rate_limited"
    MONTHLY_QUOTA_EXCEEDED = "monthly_quota_exceeded"
    PAYLOAD_TOO_LARGE = "payload_too_large"
    """413: over the endpoint's size limit (a georeferencer image over 200 MB)."""
    INVALID_RESPONSE = "invalid_response"
    NETWORK_ERROR = "network_error"
    TIMEOUT = "timeout"
    # Hosted datasets and tilesets.
    HOSTED_DATASETS_UNAVAILABLE = "hosted_datasets_unavailable"
    """403: the account has no hosted datasets."""
    DATASET_EXISTS = "dataset_exists"
    """409: a dataset of the project already has the name."""
    INVALID_DATASET = "invalid_dataset"
    INVALID_FEATURE = "invalid_feature"
    """400: a feature or patch in a write isn't valid (the message says which); nothing was written."""
    INVALID_FILTER = "invalid_filter"
    """400: a ``filter`` of a feature read or export names no column, an unknown op or a value of the wrong type."""
    INVALID_PROPERTIES = "invalid_properties"
    """400: ``properties`` names a column the dataset doesn't have."""
    FILTER_TOO_BROAD = "filter_too_broad"
    """400: a filtered read, count or export ran too long. Add a bbox or a narrower filter."""
    READS_BUSY = "reads_busy"
    """503: too many filtered reads are running for the project. Retried (``Retry-After: 1``)."""
    DATASET_IN_USE = "dataset_in_use"
    """409: a tileset uses the dataset (or the column)."""
    INVALID_TILESET = "invalid_tileset"
    DASHBOARD_ONLY = "dashboard_only"
    """400: a tile source over your own database, managed in the dashboard only."""
    WORKER_UNAVAILABLE = "worker_unavailable"
    """503 from ``tilesets.update``: the change was saved, but the tileset's worker couldn't take it yet. Not retried;
    ``tilesets.deploy`` applies it. Also the ``code`` of ``tilesets.create``'s ``deployError``."""
    # Pre-built tiles.
    NOT_BUILT = "not_built"
    """400 from ``tilesets.build``: pre-built tiles are off for the tileset (``tilesets.update(name, tiles="built")``)."""
    NOT_RUNNING = "not_running"
    """409 from ``tilesets.build``: the tileset is paused or failed; ``tilesets.deploy`` it first."""
    BUILD_BACKOFF = "build_backoff"
    """429 from ``tilesets.build``: its last two builds failed; ``retry_after`` says when. Not retried."""
    TILE_BUILDS_OFF = "tile_builds_off"
    """400: this server doesn't build tilesets."""
    # Georeferencer.
    NOT_PUBLISHED = "not_published"
    """404 from ``georef.download``: the map hasn't been published yet."""
    BUSY = "busy"
    """503 from ``georef.upload``: another upload to the project is still arriving. Try again in a minute."""
    # Isochrone refreshes.
    NOT_ISOCHRONE = "not_isochrone"
    GEOFENCE_CHANGED = "geofence_changed"
    """409: the geofence was replaced or deleted while its isochrone was being computed."""
    REFRESH_RUNNING = "refresh_running"
    """409: another bulk refresh for the project is running."""
    ROUTING_UNAVAILABLE = "routing_unavailable"
    """502: the routing engine failed; the stored polygon stays."""
    ROUTING_NOT_CONFIGURED = "routing_not_configured"
    # Trips with stops.
    TRIP_CHANGED = "trip_changed"
    """409: the trip was restarted or deleted while the change was being worked out."""
    TASK_TAKEN = "task_taken"
    """409: another active trip (or another geofence) already has the ``external_project_id`` +
    ``external_task_id`` pair."""
    # Device attestation.
    ATTESTATION_OFF = "attestation_off"
    ATTESTATION_NOT_CONFIGURED = "attestation_not_configured"
    INVALID_NONCE = "invalid_nonce"
    INVALID_ATTESTATION = "invalid_attestation"
    ATTESTATION_KEY_UNKNOWN = "attestation_key_unknown"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def parse(cls, value: str) -> Union[ErrorCode, str]:
        """The matching member, or ``value`` unchanged when the code is one the SDK doesn't know yet."""
        try:
            return cls(value)
        except ValueError:
            return value


class MapSocketError(Exception):
    """The one error type the SDK raises for failed API calls.

    Attributes:
        status: HTTP status of the response. ``0`` when no response arrived (network error or timeout).
        code: The API's machine-readable code, e.g. ``invalid_input``, ``invalid_key``, ``plan_limit``,
            ``secret_key_required``, ``not_found``, ``rate_limited``, ``monthly_quota_exceeded``.
            The SDK uses ``network_error`` and ``timeout`` when no response arrived. :class:`ErrorCode` lists the
            known codes.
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
