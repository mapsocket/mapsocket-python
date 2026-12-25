"""Official Python SDK for the MapSocket API: geofencing, trips, location context and elevation.

Docs: https://mapsocket.com/docs/api/
"""

from . import types, webhooks
from ._client import AsyncMapSocket, MapSocket
from ._core import DEFAULT_BASE_URL, NOT_GIVEN, NotGiven
from ._errors import ErrorCode, MapSocketError, WebhookVerificationError
from ._version import __version__
from .types import EventType, FraudLevel, FraudSignalCode
from .webhooks import verify_webhook

__all__ = [
    "DEFAULT_BASE_URL",
    "NOT_GIVEN",
    "AsyncMapSocket",
    "ErrorCode",
    "EventType",
    "FraudLevel",
    "FraudSignalCode",
    "MapSocket",
    "MapSocketError",
    "NotGiven",
    "WebhookVerificationError",
    "__version__",
    "types",
    "verify_webhook",
    "webhooks",
]
