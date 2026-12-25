from __future__ import annotations

from types import TracebackType
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence, Type, Union, cast

import httpx

from ._core import NOT_GIVEN, DateLike, NotGiven, Request, compact, fix_body, lat_lng, make_config, query
from ._errors import MapSocketError
from ._transport import AsyncTransport, SyncTransport
from .resources import (
    AsyncBeacons,
    AsyncDatasets,
    AsyncEvents,
    AsyncFraud,
    AsyncGeofences,
    AsyncGeoref,
    AsyncPlaces,
    AsyncTilesets,
    AsyncTrips,
    AsyncUsers,
    Beacons,
    Datasets,
    Events,
    Fraud,
    Geofences,
    Georef,
    Places,
    Tilesets,
    Trips,
    Users,
)
from .types import (
    BeaconSighting,
    ContextResult,
    DeviceType,
    ElevationProfile,
    ElevationResult,
    LatLng,
    Place,
    TrackResult,
)

__all__ = ["AsyncMapSocket", "MapSocket"]

MAX_ELEVATION_POINTS = 100


def _context(latitude: float, longitude: float) -> Request:
    return Request("GET", "/context", params={"coordinates": lat_lng(latitude, longitude)})


def _search_places(
    latitude: float,
    longitude: float,
    radius: Optional[float],
    limit: Optional[int],
    chains: Optional[Sequence[str]],
    categories: Optional[Sequence[str]],
) -> Request:
    params = query(
        {
            "near": lat_lng(latitude, longitude),
            "radius": radius,
            "limit": limit,
            "chains": chains,
            "categories": categories,
        }
    )
    return Request("GET", "/search/places", params=params, unwrap="places")


def _elevation(points: Sequence[LatLng], units: Literal["m", "ft"]) -> Request:
    if not points or len(points) > MAX_ELEVATION_POINTS:
        raise MapSocketError(
            0, "invalid_request", f"elevation() takes 1-{MAX_ELEVATION_POINTS} points, got {len(points)}."
        )
    locations = "|".join(lat_lng(lat, lng) for lat, lng in points)
    return Request("GET", "/elevation", params={"locations": locations, "units": units})


LineLike = Union[Sequence[LatLng], Mapping[str, Any]]
"""A GeoJSON LineString, or its points as ``(latitude, longitude)`` pairs."""


def _elevation_profile(
    line: Optional[LineLike],
    polyline: Optional[str],
    precision: Optional[int],
    samples: Optional[int],
    spacing: Optional[float],
    units: Optional[Literal["m", "ft"]],
) -> Request:
    if (line is None) == (polyline is None):
        raise MapSocketError(0, "invalid_request", "elevation_profile() takes either line= or polyline=")
    if samples is not None and spacing is not None:
        raise MapSocketError(0, "invalid_request", "elevation_profile() takes samples= or spacing=, not both")
    body: Dict[str, Any] = {}
    if isinstance(line, Mapping):
        body["line"] = dict(line)
    elif line is not None:
        body["line"] = {"type": "LineString", "coordinates": [[lng, lat] for lat, lng in line]}
    body.update(
        compact(
            {
                "polyline": polyline if polyline is not None else NOT_GIVEN,
                "precision": precision if precision is not None else NOT_GIVEN,
                "samples": samples if samples is not None else NOT_GIVEN,
                "spacing": spacing if spacing is not None else NOT_GIVEN,
                "units": units if units is not None else NOT_GIVEN,
            }
        )
    )
    return Request("POST", "/elevation/profile", json=body)


class MapSocket:
    """Synchronous MapSocket client.

    >>> from mapsocket import MapSocket
    >>> client = MapSocket(secret_key="sk_live_example")
    >>> result = client.track(user_id="driver-42", latitude=38.7101, longitude=-9.1405)

    Args:
        secret_key: A secret key (``sk_live_…``), or a publishable key (``pk_live_…``) for the calls it allows.
            Defaults to the ``MAPSOCKET_SECRET_KEY`` environment variable.
        base_url: API origin, default ``https://api.mapsocket.com`` (the SDK adds ``/v1``).
        timeout: Seconds per attempt, default 10.
        max_retries: Retries after the first attempt for 429 ``rate_limited``, 502/503/504 and network errors.
            Default 3; 0 disables retrying.
        http_client: An ``httpx.Client`` to use (proxies, custom transports). The SDK won't close it.
        default_headers: Extra headers for every request.
    """

    geofences: Geofences
    trips: Trips
    events: Events
    users: Users
    beacons: Beacons
    places: Places
    fraud: Fraud
    datasets: Datasets
    tilesets: Tilesets
    georef: Georef

    def __init__(
        self,
        secret_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
        http_client: Optional[httpx.Client] = None,
        default_headers: Optional[Mapping[str, str]] = None,
    ) -> None:
        config = make_config(secret_key, base_url, timeout, max_retries, default_headers)
        self._transport = SyncTransport(config, http_client)
        self.geofences = Geofences(self._transport)
        self.trips = Trips(self._transport)
        self.events = Events(self._transport)
        self.users = Users(self._transport)
        self.beacons = Beacons(self._transport)
        self.places = Places(self._transport)
        self.fraud = Fraud(self._transport)
        self.datasets = Datasets(self._transport)
        self.tilesets = Tilesets(self._transport)
        self.georef = Georef(self._transport)

    @property
    def base_url(self) -> str:
        return self._transport.config.base_url

    def track(
        self,
        *,
        user_id: str,
        latitude: float,
        longitude: float,
        accuracy: Union[float, NotGiven] = NOT_GIVEN,
        device_id: Union[str, NotGiven] = NOT_GIVEN,
        stopped: Union[bool, NotGiven] = NOT_GIVEN,
        foreground: Union[bool, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        device_type: Union[DeviceType, NotGiven] = NOT_GIVEN,
        device_os: Union[str, NotGiven] = NOT_GIVEN,
        device_make: Union[str, NotGiven] = NOT_GIVEN,
        device_model: Union[str, NotGiven] = NOT_GIVEN,
        mocked: Union[bool, NotGiven] = NOT_GIVEN,
        speed: Union[float, NotGiven] = NOT_GIVEN,
        course: Union[float, NotGiven] = NOT_GIVEN,
        emulator: Union[bool, NotGiven] = NOT_GIVEN,
        rooted: Union[bool, NotGiven] = NOT_GIVEN,
        webdriver: Union[bool, NotGiven] = NOT_GIVEN,
        ip: Union[str, NotGiven] = NOT_GIVEN,
        time_zone: Union[str, NotGiven] = NOT_GIVEN,
        beacons: Union[Sequence[BeaconSighting], NotGiven] = NOT_GIVEN,
        recorded_at: Union[DateLike, NotGiven] = NOT_GIVEN,
        updated_at: Union[DateLike, NotGiven] = NOT_GIVEN,
    ) -> TrackResult:
        """``POST /v1/track``: record a location; returns the user, any events it fired, and where they are.

        ``speed`` (m/s), ``course`` (degrees), ``emulator``, ``rooted`` and ``webdriver`` are what the device reports;
        they only add to the user's fraud score. ``ip`` is the end user's IP address for the network signals (Tor,
        datacenter, IP country); send it with a secret key from your server. MapSocket keeps only facts derived from
        it, never the address. ``time_zone`` is the device's IANA time zone (e.g. ``Europe/Lisbon``, at most 64
        characters) for the time-zone signal. A name the API doesn't know is ignored (no signal); one over 64
        characters is refused (400 ``invalid_input``).
        """
        body = fix_body(
            user_id=user_id,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            device_id=device_id,
            stopped=stopped,
            foreground=foreground,
            description=description,
            metadata=metadata,
            device_type=device_type,
            device_os=device_os,
            device_make=device_make,
            device_model=device_model,
            mocked=mocked,
            speed=speed,
            course=course,
            emulator=emulator,
            rooted=rooted,
            webdriver=webdriver,
            ip=ip,
            time_zone=time_zone,
            beacons=beacons,
            recorded_at=recorded_at,
            updated_at=updated_at,
        )
        return cast(TrackResult, self._transport.send(Request("POST", "/track", json=body)))

    def context(self, latitude: float, longitude: float) -> ContextResult:
        """``GET /v1/context``: geofences, place, country and state at a point. Records nothing."""
        return cast(ContextResult, self._transport.send(_context(latitude, longitude)))

    def search_places(
        self,
        latitude: float,
        longitude: float,
        *,
        radius: Optional[float] = None,
        limit: Optional[int] = None,
        chains: Optional[Sequence[str]] = None,
        categories: Optional[Sequence[str]] = None,
    ) -> List[Place]:
        """``GET /v1/search/places``: places near a point. ``radius`` meters (default 1000, max 10,000),
        ``limit`` default 10 (max 100), ``chains`` / ``categories`` filter by slug."""
        req = _search_places(latitude, longitude, radius, limit, chains, categories)
        return cast(List[Place], self._transport.send(req))

    def elevation(self, points: Sequence[LatLng], *, units: Literal["m", "ft"] = "m") -> ElevationResult:
        """``GET /v1/elevation`` for 1-100 ``(latitude, longitude)`` points."""
        return cast(ElevationResult, self._transport.send(_elevation(points, units)))

    def elevation_profile(
        self,
        *,
        line: Optional[LineLike] = None,
        polyline: Optional[str] = None,
        precision: Optional[int] = None,
        samples: Optional[int] = None,
        spacing: Optional[float] = None,
        units: Optional[Literal["m", "ft"]] = None,
    ) -> ElevationProfile:
        """``POST /v1/elevation/profile``: elevations sampled evenly along a line, with its length, min and max,
        ascent and descent.

        Give ``line`` (``(latitude, longitude)`` pairs or a GeoJSON LineString, 2-1,000 points) or ``polyline`` (a
        Google encoded polyline; ``precision`` 5, the default, or 6). ``samples`` (2-100, default 100) or
        ``spacing`` (meters between samples; at most 100 samples that way, else 400). ``units`` (``m`` or ``ft``)
        is for the elevations and totals; distances are always meters. One API call per request.
        """
        req = _elevation_profile(line, polyline, precision, samples, spacing, units)
        return cast(ElevationProfile, self._transport.send(req))

    def close(self) -> None:
        """Close the HTTP connection pool (unless you passed your own ``http_client``)."""
        self._transport.close()

    def __enter__(self) -> MapSocket:
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"MapSocket(base_url={self.base_url!r})"


class AsyncMapSocket:
    """Asynchronous MapSocket client; same API as :class:`MapSocket` with ``await``.

    >>> async with AsyncMapSocket(secret_key="sk_live_example") as client:
    ...     result = await client.track(user_id="driver-42", latitude=38.7101, longitude=-9.1405)
    """

    geofences: AsyncGeofences
    trips: AsyncTrips
    events: AsyncEvents
    users: AsyncUsers
    beacons: AsyncBeacons
    places: AsyncPlaces
    fraud: AsyncFraud
    datasets: AsyncDatasets
    tilesets: AsyncTilesets
    georef: AsyncGeoref

    def __init__(
        self,
        secret_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
        http_client: Optional[httpx.AsyncClient] = None,
        default_headers: Optional[Mapping[str, str]] = None,
    ) -> None:
        config = make_config(secret_key, base_url, timeout, max_retries, default_headers)
        self._transport = AsyncTransport(config, http_client)
        self.geofences = AsyncGeofences(self._transport)
        self.trips = AsyncTrips(self._transport)
        self.events = AsyncEvents(self._transport)
        self.users = AsyncUsers(self._transport)
        self.beacons = AsyncBeacons(self._transport)
        self.places = AsyncPlaces(self._transport)
        self.fraud = AsyncFraud(self._transport)
        self.datasets = AsyncDatasets(self._transport)
        self.tilesets = AsyncTilesets(self._transport)
        self.georef = AsyncGeoref(self._transport)

    @property
    def base_url(self) -> str:
        return self._transport.config.base_url

    async def track(
        self,
        *,
        user_id: str,
        latitude: float,
        longitude: float,
        accuracy: Union[float, NotGiven] = NOT_GIVEN,
        device_id: Union[str, NotGiven] = NOT_GIVEN,
        stopped: Union[bool, NotGiven] = NOT_GIVEN,
        foreground: Union[bool, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        device_type: Union[DeviceType, NotGiven] = NOT_GIVEN,
        device_os: Union[str, NotGiven] = NOT_GIVEN,
        device_make: Union[str, NotGiven] = NOT_GIVEN,
        device_model: Union[str, NotGiven] = NOT_GIVEN,
        mocked: Union[bool, NotGiven] = NOT_GIVEN,
        speed: Union[float, NotGiven] = NOT_GIVEN,
        course: Union[float, NotGiven] = NOT_GIVEN,
        emulator: Union[bool, NotGiven] = NOT_GIVEN,
        rooted: Union[bool, NotGiven] = NOT_GIVEN,
        webdriver: Union[bool, NotGiven] = NOT_GIVEN,
        ip: Union[str, NotGiven] = NOT_GIVEN,
        time_zone: Union[str, NotGiven] = NOT_GIVEN,
        beacons: Union[Sequence[BeaconSighting], NotGiven] = NOT_GIVEN,
        recorded_at: Union[DateLike, NotGiven] = NOT_GIVEN,
        updated_at: Union[DateLike, NotGiven] = NOT_GIVEN,
    ) -> TrackResult:
        body = fix_body(
            user_id=user_id,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            device_id=device_id,
            stopped=stopped,
            foreground=foreground,
            description=description,
            metadata=metadata,
            device_type=device_type,
            device_os=device_os,
            device_make=device_make,
            device_model=device_model,
            mocked=mocked,
            speed=speed,
            course=course,
            emulator=emulator,
            rooted=rooted,
            webdriver=webdriver,
            ip=ip,
            time_zone=time_zone,
            beacons=beacons,
            recorded_at=recorded_at,
            updated_at=updated_at,
        )
        return cast(TrackResult, await self._transport.send(Request("POST", "/track", json=body)))

    async def context(self, latitude: float, longitude: float) -> ContextResult:
        return cast(ContextResult, await self._transport.send(_context(latitude, longitude)))

    async def search_places(
        self,
        latitude: float,
        longitude: float,
        *,
        radius: Optional[float] = None,
        limit: Optional[int] = None,
        chains: Optional[Sequence[str]] = None,
        categories: Optional[Sequence[str]] = None,
    ) -> List[Place]:
        req = _search_places(latitude, longitude, radius, limit, chains, categories)
        return cast(List[Place], await self._transport.send(req))

    async def elevation(
        self, points: Sequence[LatLng], *, units: Literal["m", "ft"] = "m"
    ) -> ElevationResult:
        return cast(ElevationResult, await self._transport.send(_elevation(points, units)))

    async def elevation_profile(
        self,
        *,
        line: Optional[LineLike] = None,
        polyline: Optional[str] = None,
        precision: Optional[int] = None,
        samples: Optional[int] = None,
        spacing: Optional[float] = None,
        units: Optional[Literal["m", "ft"]] = None,
    ) -> ElevationProfile:
        req = _elevation_profile(line, polyline, precision, samples, spacing, units)
        return cast(ElevationProfile, await self._transport.send(req))

    async def close(self) -> None:
        await self._transport.close()

    async def __aenter__(self) -> AsyncMapSocket:
        return self

    async def __aexit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        await self.close()

    def __repr__(self) -> str:
        return f"AsyncMapSocket(base_url={self.base_url!r})"
