"""Typed shapes of MapSocket API objects.

Responses are plain ``dict`` objects decoded from JSON, typed as :class:`typing.TypedDict` so editors and type
checkers know the keys. Keys keep the API's camelCase spelling (``externalId``, ``createdAt``). Every key is
declared optional (``total=False``) because the API may add fields and omit ones that don't apply.
"""

from __future__ import annotations

import enum
from typing import Any, Dict, List, Literal, Optional, Tuple, TypedDict, Union

__all__ = [
    "Beacon",
    "BeaconRef",
    "BeaconSighting",
    "Chain",
    "CheckPoint",
    "ContextResult",
    "DeviceType",
    "ElevationPoint",
    "ElevationResult",
    "EventType",
    "EventVerification",
    "FraudBlockItem",
    "FraudBlockResult",
    "FraudInfo",
    "FraudUnblockResult",
    "GeoEvent",
    "Geofence",
    "GeofenceCheckResult",
    "GeofenceRef",
    "GeofenceType",
    "Geometry",
    "ImportResult",
    "LatLng",
    "Place",
    "PlaceRef",
    "Point",
    "PointCheckResult",
    "RegionRef",
    "TrackResult",
    "TrackedUser",
    "TravelMode",
    "Trip",
    "TripDelay",
    "TripEta",
    "TripResult",
    "TripStatus",
    "WebhookEvent",
]

LatLng = Tuple[float, float]
"""A ``(latitude, longitude)`` pair. Note GeoJSON ``coordinates`` are the other way round, ``[longitude, latitude]``."""

TravelMode = Literal["foot", "bike", "car", "truck", "motorbike"]
GeofenceType = Literal["circle", "polygon", "isochrone"]
TripStatus = Literal["started", "approaching", "arrived", "completed", "canceled", "expired"]
EventVerification = Literal["unverified", "accepted", "rejected"]
DeviceType = Literal["iOS", "Android", "Web", "Other"]


class EventType(str, enum.Enum):
    """Known event types. Events carry ``type`` as a plain string, so compare with ``==``::

        if event["type"] == EventType.ENTERED_GEOFENCE: ...

    New types may appear before the SDK knows them; :meth:`parse` returns the raw string for those.
    """

    ENTERED_GEOFENCE = "user.entered_geofence"
    EXITED_GEOFENCE = "user.exited_geofence"
    DWELLED_IN_GEOFENCE = "user.dwelled_in_geofence"
    ENTERED_PLACE = "user.entered_place"
    EXITED_PLACE = "user.exited_place"
    ENTERED_REGION_COUNTRY = "user.entered_region_country"
    EXITED_REGION_COUNTRY = "user.exited_region_country"
    ENTERED_REGION_STATE = "user.entered_region_state"
    EXITED_REGION_STATE = "user.exited_region_state"
    ENTERED_BEACON = "user.entered_beacon"
    EXITED_BEACON = "user.exited_beacon"
    STARTED_TRIP = "user.started_trip"
    UPDATED_TRIP = "user.updated_trip"
    APPROACHING_TRIP_DESTINATION = "user.approaching_trip_destination"
    ARRIVED_AT_TRIP_DESTINATION = "user.arrived_at_trip_destination"
    ARRIVED_AT_WRONG_TRIP_DESTINATION = "user.arrived_at_wrong_trip_destination"
    STOPPED_TRIP = "user.stopped_trip"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def parse(cls, value: str) -> Union[EventType, str]:
        """The matching member, or ``value`` unchanged when the type is one the SDK doesn't know yet."""
        try:
            return cls(value)
        except ValueError:
            return value


# ---------------------------------------------------------------- geometry


class Point(TypedDict):
    """GeoJSON Point. ``coordinates`` is ``[longitude, latitude]``."""

    type: Literal["Point"]
    coordinates: List[float]


class Geometry(TypedDict):
    """Any GeoJSON geometry (Point, Polygon or MultiPolygon here)."""

    type: str
    coordinates: Any


# ---------------------------------------------------------------- references embedded in other objects


class GeofenceRef(TypedDict, total=False):
    id: str
    tag: str
    externalId: str
    description: str
    metadata: Dict[str, Any]


class Chain(TypedDict, total=False):
    slug: str
    name: str


class PlaceRef(TypedDict, total=False):
    id: str
    name: str
    chain: Optional[Chain]
    categories: List[str]


class RegionRef(TypedDict, total=False):
    type: Literal["country", "state"]
    code: str
    name: str
    flag: Optional[str]
    allowed: bool


class BeaconRef(TypedDict, total=False):
    id: str
    tag: str
    externalId: str
    description: str


# ---------------------------------------------------------------- resources


class Geofence(TypedDict, total=False):
    id: str
    projectId: str
    type: GeofenceType
    tag: str
    externalId: str
    externalProjectId: Optional[str]
    externalTaskId: Optional[str]
    description: str
    metadata: Dict[str, Any]
    geometry: Geometry
    radius: Optional[float]
    center: Optional[Point]
    minutes: Optional[int]
    mode: Optional[str]
    dwellThresholdMinutes: Optional[int]
    enabled: bool
    userIds: List[str]
    ip: List[str]
    stopDetection: Optional[bool]
    operatingHours: Optional[Dict[str, List[List[str]]]]
    timezone: Optional[str]
    currentlyOperating: bool
    disableAfter: Optional[str]
    deleteAfter: Optional[str]
    createdAt: str
    updatedAt: str
    distance: float
    """Searches only: meters from the search point to the geofence's edge."""


class GeoEvent(TypedDict, total=False):
    id: str
    projectId: str
    type: str
    """One of :class:`EventType`'s values, or a newer type."""
    userId: str
    deviceId: Optional[str]
    geofence: Optional[GeofenceRef]
    place: Optional[PlaceRef]
    region: Optional[RegionRef]
    beacon: Optional[BeaconRef]
    trip: Optional[Dict[str, Any]]
    location: Optional[Point]
    accuracy: Optional[float]
    confidence: Optional[int]
    duration: Optional[float]
    currentlyOperating: Optional[bool]
    verification: EventVerification
    verifiedAt: Optional[str]
    createdAt: str
    actualCreatedAt: str


class FraudInfo(TypedDict, total=False):
    passed: bool
    bypassed: bool
    blocked: bool
    blockedUntil: Optional[str]
    mocked: bool
    jumped: bool
    inaccurate: bool
    countryNotAllowed: bool
    failureReasons: List[str]
    lastMockedAt: Optional[str]
    lastJumpedAt: Optional[str]
    lastInaccurateAt: Optional[str]


class TrackedUser(TypedDict, total=False):
    id: str
    projectId: str
    userId: str
    deviceId: Optional[str]
    description: Optional[str]
    location: Optional[Point]
    accuracy: Optional[float]
    stopped: Optional[bool]
    foreground: Optional[bool]
    deviceType: Optional[str]
    deviceOS: Optional[str]
    deviceMake: Optional[str]
    deviceModel: Optional[str]
    geofenceIds: List[str]
    geofences: List[GeofenceRef]
    place: Optional[PlaceRef]
    country: Optional[RegionRef]
    state: Optional[RegionRef]
    beacons: List[BeaconRef]
    fraud: FraudInfo
    trip: Optional[Trip]
    metadata: Optional[Dict[str, Any]]
    lastSeenAt: str
    updatedAt: str
    createdAt: str
    distance: float
    """``users.search`` only: meters from the search point."""


class TripEta(TypedDict, total=False):
    duration: float
    """Minutes."""
    distance: float
    """Meters."""
    source: Literal["routing", "estimate"]


class TripDelay(TypedDict, total=False):
    scheduledArrivalTimeDelay: float
    """Minutes late (negative: early)."""
    delayed: bool


class Trip(TypedDict, total=False):
    id: str
    projectId: str
    externalId: str
    userId: str
    mode: TravelMode
    status: TripStatus
    externalProjectId: Optional[str]
    externalTaskId: Optional[str]
    destinationGeofenceTag: Optional[str]
    destinationGeofenceExternalId: Optional[str]
    destinationLocation: Optional[Point]
    approachingThreshold: int
    scheduledArrivalAt: Optional[str]
    metadata: Dict[str, Any]
    eta: Optional[TripEta]
    delay: Optional[TripDelay]
    startedAt: str
    approachingAt: Optional[str]
    arrivedAt: Optional[str]
    endedAt: Optional[str]
    createdAt: str
    updatedAt: str


class Beacon(TypedDict, total=False):
    id: str
    projectId: str
    tag: str
    externalId: str
    description: str
    type: Literal["ibeacon", "eddystone"]
    uuid: Optional[str]
    major: Optional[str]
    minor: Optional[str]
    uid: Optional[str]
    instance: Optional[str]
    location: Optional[Point]
    metadata: Dict[str, Any]
    enabled: bool
    createdAt: str
    updatedAt: str


class Place(TypedDict, total=False):
    id: str
    projectId: Optional[str]
    name: str
    chain: Optional[Chain]
    categories: List[str]
    geometry: Geometry
    source: Literal["osm", "custom"]
    externalId: Optional[str]
    metadata: Dict[str, Any]
    distance: float


# ---------------------------------------------------------------- call results


class TrackResult(TypedDict, total=False):
    user: TrackedUser
    events: List[GeoEvent]
    geofences: List[GeofenceRef]
    place: Optional[PlaceRef]
    country: Optional[RegionRef]
    state: Optional[RegionRef]


class ContextResult(TypedDict, total=False):
    geofences: List[GeofenceRef]
    place: Optional[PlaceRef]
    country: Optional[RegionRef]
    state: Optional[RegionRef]


class ElevationPoint(TypedDict, total=False):
    latitude: float
    longitude: float
    elevation: Optional[float]
    """``None`` where there is no elevation data."""


class ElevationResult(TypedDict, total=False):
    units: Literal["m", "ft"]
    elevations: List[ElevationPoint]


class PointCheckResult(TypedDict, total=False):
    id: Optional[str]
    latitude: float
    longitude: float
    inside: bool
    geofences: List[GeofenceRef]


class GeofenceCheckResult(TypedDict, total=False):
    inside: bool
    distance: float
    """Meters to the geofence's edge (0 inside)."""
    geofence: GeofenceRef


class ImportResult(TypedDict, total=False):
    imported: int
    created: int
    updated: int


class TripResult(TypedDict, total=False):
    trip: Trip
    events: List[GeoEvent]


class FraudBlockResult(TypedDict, total=False):
    blocked: int


class FraudUnblockResult(TypedDict, total=False):
    unblocked: int


class WebhookEvent(TypedDict, total=False):
    """The body MapSocket POSTs to your webhook endpoint."""

    id: str
    type: str
    createdAt: str
    projectId: str
    event: GeoEvent
    user: Optional[TrackedUser]


# ---------------------------------------------------------------- inputs


class _BeaconSightingBase(TypedDict):
    type: Literal["ibeacon", "eddystone"]


class BeaconSighting(_BeaconSightingBase, total=False):
    """A beacon seen by the device: ``uuid``/``major``/``minor`` for iBeacon, ``uid``/``instance`` for Eddystone."""

    uuid: str
    major: Union[str, int]
    minor: Union[str, int]
    uid: str
    instance: str


class _CheckPointBase(TypedDict):
    latitude: float
    longitude: float


class CheckPoint(_CheckPointBase, total=False):
    """A point for ``geofences.check``; ``id`` is echoed back so you can match results."""

    id: str


class _FraudBlockItemBase(TypedDict):
    userId: str


class FraudBlockItem(_FraudBlockItemBase, total=False):
    durationMs: int
    """Block for this long; omit to block until unblocked."""
    description: str
