"""Transport shared by the sync and async clients: request building, error mapping and retries."""

from __future__ import annotations

import datetime as _dt
import email.utils
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple, Union

import httpx

from ._errors import MapSocketError
from ._version import __version__

DEFAULT_BASE_URL = "https://api.mapsocket.com"
DEFAULT_TIMEOUT = 10.0
DEFAULT_MAX_RETRIES = 3
USER_AGENT = f"mapsocket-python/{__version__}"

# Backoff before retry n (0-based): min(MAX_BACKOFF, INITIAL_BACKOFF * 2**n), with full jitter.
INITIAL_BACKOFF = 0.5
MAX_BACKOFF = 8.0
# A Retry-After longer than this is not waited out; the error is raised so the caller can decide.
MAX_RETRY_AFTER = 60.0

RETRYABLE_STATUSES = frozenset({502, 503, 504})


class NotGiven:
    """Sentinel for "argument not passed", so ``None`` can still mean "send null"."""

    _instance: Optional[NotGiven] = None

    def __new__(cls) -> NotGiven:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = NotGiven()

DateLike = Union[str, _dt.datetime]


def iso(value: DateLike) -> str:
    """An RFC 3339 string. Naive datetimes are taken as UTC."""
    if isinstance(value, str):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=_dt.timezone.utc)
    text = value.isoformat()
    return text[:-6] + "Z" if text.endswith("+00:00") else text


def _encode(value: Any) -> Any:
    if isinstance(value, _dt.datetime):
        return iso(value)
    return value


def compact(values: Mapping[str, Any]) -> Dict[str, Any]:
    """Drop arguments that weren't given; encode datetimes. ``None`` stays (sent as JSON null)."""
    return {k: _encode(v) for k, v in values.items() if not isinstance(v, NotGiven)}


def query(values: Mapping[str, Any]) -> Dict[str, str]:
    """Query parameters: drop unset/None, join lists with commas, booleans as true/false."""
    out: Dict[str, str] = {}
    for k, v in values.items():
        if v is None or isinstance(v, NotGiven):
            continue
        if isinstance(v, bool):
            out[k] = "true" if v else "false"
        elif isinstance(v, _dt.datetime):
            out[k] = iso(v)
        elif isinstance(v, (list, tuple, set, frozenset)):
            if v:
                out[k] = ",".join(str(x) for x in v)
        else:
            out[k] = str(v)
    return out


def lat_lng(latitude: float, longitude: float) -> str:
    return f"{_num(latitude)},{_num(longitude)}"


def _num(x: float) -> str:
    # Plain decimal (never exponent notation, which the API's "lat,lng" parser rejects), up to 10 places.
    text = format(float(x), ".10f").rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def to_point(value: Union[Tuple[float, float], Sequence[float], Mapping[str, Any]]) -> Dict[str, Any]:
    """A GeoJSON Point from a ``(latitude, longitude)`` pair, or a Point dict passed through."""
    if isinstance(value, Mapping):
        return dict(value)
    lat, lng = value
    return {"type": "Point", "coordinates": [lng, lat]}


def path_segment(value: str) -> str:
    """Percent-encode one path segment (tags may contain ``:``; ids are user-supplied)."""
    from urllib.parse import quote

    return quote(str(value), safe="")


@dataclass
class Request:
    method: str
    path: str
    params: Dict[str, str] = field(default_factory=dict)
    json: Any = None
    content: Optional[str] = None
    content_type: Optional[str] = None
    unwrap: Optional[str] = None
    """Return ``body[unwrap]`` instead of the whole body."""


@dataclass
class Config:
    secret_key: str
    base_url: str
    timeout: float
    max_retries: int
    headers: Dict[str, str]


def make_config(
    secret_key: Optional[str],
    base_url: Optional[str],
    timeout: Optional[float],
    max_retries: Optional[int],
    default_headers: Optional[Mapping[str, str]],
) -> Config:
    import os

    key = secret_key if secret_key is not None else os.environ.get("MAPSOCKET_SECRET_KEY")
    if not key or not key.strip():
        raise MapSocketError(
            0,
            "missing_key",
            "No API key. Pass secret_key='sk_live_…' or set the MAPSOCKET_SECRET_KEY environment variable.",
        )
    url = (base_url or os.environ.get("MAPSOCKET_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    if url.endswith("/v1"):
        url = url[: -len("/v1")]
    headers = {
        "Authorization": key.strip(),
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    if default_headers:
        headers.update(default_headers)
    return Config(
        secret_key=key.strip(),
        base_url=url,
        timeout=DEFAULT_TIMEOUT if timeout is None else float(timeout),
        max_retries=DEFAULT_MAX_RETRIES if max_retries is None else max(0, int(max_retries)),
        headers=headers,
    )


def build_kwargs(config: Config, req: Request) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "method": req.method,
        "url": f"{config.base_url}/v1{req.path}",
        "params": req.params or None,
    }
    if req.content is not None:
        kwargs["content"] = req.content.encode("utf-8")
        kwargs["headers"] = {"Content-Type": req.content_type or "text/plain"}
    elif req.json is not None:
        kwargs["json"] = req.json
    return kwargs


def parse_retry_after(value: Optional[str]) -> Optional[float]:
    """Seconds from a Retry-After header: delta-seconds or an HTTP date."""
    if not value:
        return None
    value = value.strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=_dt.timezone.utc)
    return max(0.0, when.timestamp() - time.time())


def error_from_response(response: httpx.Response) -> MapSocketError:
    retry_after = parse_retry_after(response.headers.get("retry-after"))
    code = f"http_{response.status_code}"
    message = response.reason_phrase or f"HTTP {response.status_code}"
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        err = body["error"]
        code = str(err.get("code") or code)
        message = str(err.get("message") or message)
    elif response.text:
        message = response.text[:500]
    return MapSocketError(response.status_code, code, message, retry_after)


def error_from_exception(exc: httpx.TransportError) -> MapSocketError:
    if isinstance(exc, httpx.TimeoutException):
        return MapSocketError(0, "timeout", f"Request timed out: {exc}")
    return MapSocketError(0, "network_error", f"Network error: {exc}")


def should_retry(error: MapSocketError) -> bool:
    if error.status == 0:
        return True
    if error.status == 429:
        return error.code == "rate_limited"
    return error.status in RETRYABLE_STATUSES


def retry_delay(attempt: int, error: MapSocketError) -> Optional[float]:
    """Seconds to wait before retry number ``attempt`` (0-based), or ``None`` not to retry."""
    if error.retry_after is not None:
        if error.retry_after > MAX_RETRY_AFTER:
            return None
        # Jitter on top so many clients told the same Retry-After don't all return at once.
        return error.retry_after + random.uniform(0, 0.25)
    cap = min(MAX_BACKOFF, INITIAL_BACKOFF * (2**attempt))
    return random.uniform(cap / 2, cap)


def decode(response: httpx.Response, req: Request) -> Any:
    if response.status_code == 204 or not response.content:
        return None
    try:
        body = response.json()
    except ValueError as exc:
        raise MapSocketError(
            response.status_code, "invalid_response", "The API returned a response that isn't JSON."
        ) from exc
    if req.unwrap is not None and isinstance(body, dict):
        return body.get(req.unwrap)
    return body
