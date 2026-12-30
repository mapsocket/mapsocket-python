"""Typed shapes of MapSocket API objects.

Responses are plain ``dict`` objects decoded from JSON, typed as :class:`typing.TypedDict` so editors and type
checkers know the keys. Keys keep the API's camelCase spelling (``externalId``, ``createdAt``). Every key is
declared optional (``total=False``) because the API may add fields and omit ones that don't apply.
"""

from __future__ import annotations

import enum
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence, Tuple, TypedDict, Union, cast

__all__ = [
    "ApiErrorBody",
    "BBox",
    "Beacon",
    "BeaconRef",
    "BeaconSighting",
    "BlockEventData",
    "Chain",
    "CheckPoint",
    "ContextResult",
    "Dataset",
    "DatasetColumn",
    "DatasetColumnType",
    "DatasetGeometryType",
    "DatasetImport",
    "DatasetImportMode",
    "DatasetImportResult",
    "DatasetImportStatus",
    "DatasetTilesStatus",
    "DerivedPoints",
    "DeviceType",
    "ElevationPoint",
    "ElevationProfile",
    "ElevationProfilePoint",
    "ElevationResult",
    "EventType",
    "EventVerification",
    "FailedIsochrone",
    "Feature",
    "FeatureCollection",
    "FeatureGeometry",
    "FeatureId",
    "FeatureInput",
    "FeaturePage",
    "FeaturePatch",
    "FraudAttestResult",
    "FraudBlockItem",
    "FraudBlockResult",
    "FraudChallenge",
    "FraudCheck",
    "FraudCheckResult",
    "FraudDevice",
    "FraudInfo",
    "FraudLevel",
    "FraudNetwork",
    "FraudPlatform",
    "FraudSignal",
    "FraudSignalCode",
    "FraudSignalRecord",
    "FraudUnblockResult",
    "FraudUserResult",
    "GcpResidual",
    "GeoEvent",
    "Geofence",
    "GeofenceCheckResult",
    "GeofenceRef",
    "GeofenceType",
    "Geometry",
    "GeorefFit",
    "GeorefGcp",
    "GeorefMap",
    "GeorefResampling",
    "GeorefStatus",
    "GeorefTransform",
    "HostedLayerInput",
    "ImportResult",
    "LatLng",
    "Place",
    "PlaceRef",
    "Point",
    "PointCheckResult",
    "RefreshIsochronesResult",
    "RefreshStopReason",
    "RefreshedIsochrone",
    "RegionRef",
    "TileBuild",
    "TileBuildReason",
    "TileBuildStatus",
    "TilesMode",
    "Tileset",
    "TilesetCreateResult",
    "TilesetLayer",
    "TilesetStatus",
    "TilesetTilesStatus",
    "TrackResult",
    "TrackedUser",
    "TravelMode",
    "Trip",
    "TripDelay",
    "TripEta",
    "TripResult",
    "TripStatus",
    "TripStop",
    "TripStopEventData",
    "TripStopInput",
    "TripStopStatus",
    "WebhookEvent",
    "WriteFeaturesResult",
    "trip_stop_data",
]

LatLng = Tuple[float, float]
"""A ``(latitude, longitude)`` pair. Note GeoJSON ``coordinates`` are the other way round, ``[longitude, latitude]``."""

TravelMode = Literal["foot", "bike", "car", "truck", "motorbike"]
GeofenceType = Literal["circle", "polygon", "isochrone"]
TripStatus = Literal["started", "approaching", "arrived", "completed", "canceled", "expired"]
EventVerification = Literal["unverified", "accepted", "rejected"]
DeviceType = Literal["iOS", "Android", "Web", "Other"]
FraudPlatform = Literal["android", "ios"]
"""The platform a device attests on (``fraud.challenge``, ``fraud.attest``, ``FraudDevice["platform"]``)."""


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
    APPROACHING_TRIP_STOP = "user.approaching_trip_stop"
    """A trip with stops: the current stop is ``approachingThreshold`` minutes away. ``data`` is the stop
    (:func:`trip_stop_data`)."""
    ARRIVED_AT_TRIP_STOP = "user.arrived_at_trip_stop"
    """A trip with stops: the user reached a stop. ``data`` is the stop (:func:`trip_stop_data`)."""
    STOPPED_TRIP = "user.stopped_trip"
    FAILED_FRAUD_CHECK = "user.failed_fraud_check"
    BLOCKED = "user.blocked"
    UNBLOCKED = "user.unblocked"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def parse(cls, value: str) -> Union[EventType, str]:
        """The matching member, or ``value`` unchanged when the type is one the SDK doesn't know yet."""
        try:
            return cls(value)
        except ValueError:
            return value


class FraudLevel(str, enum.Enum):
    """Known fraud risk levels. ``level`` is a plain string, so compare with ``==``; :meth:`parse` keeps new values."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def parse(cls, value: str) -> Union[FraudLevel, str]:
        """The matching member, or ``value`` unchanged when the level is one the SDK doesn't know yet."""
        try:
            return cls(value)
        except ValueError:
            return value


class FraudSignalCode(str, enum.Enum):
    """Known fraud signal codes (``signals[].code``, ``failureReasons``). Compare with ``==``; :meth:`parse` keeps
    codes the SDK doesn't know yet."""

    JUMPED_SINGLE_DEVICE = "fraud_jumped_single_device"
    JUMPED_MULTIPLE_DEVICES = "fraud_jumped_multiple_devices"
    MOCKED_FROM_MOCK_PROVIDER = "fraud_mocked_from_mock_provider"
    INACCURATE_EXCEEDED_ACCURACY_THRESHOLD = "fraud_inaccurate_exceeded_accuracy_threshold"
    COUNTRY_NOT_ALLOWED = "country_not_allowed"
    USER_BLOCKED = "user_blocked"
    TELEPORT_PATTERN = "fraud_teleport_pattern"
    SPEED_MISMATCH = "fraud_speed_mismatch"
    TOO_REGULAR = "fraud_too_regular"
    STATIC_PRECISION = "fraud_static_precision"
    CLOCK_SKEW = "fraud_clock_skew"
    SHARED_DEVICE = "fraud_shared_device"
    CROWDED_SPOT = "fraud_crowded_spot"
    EMULATOR = "fraud_emulator"
    ROOTED = "fraud_rooted"
    AUTOMATION = "fraud_automation"
    IP_TOR = "fraud_ip_tor"
    IP_DATACENTER = "fraud_ip_datacenter"
    IP_VPN = "fraud_ip_vpn"
    IP_PROXY = "fraud_ip_proxy"
    IP_COUNTRY_MISMATCH = "fraud_ip_country_mismatch"
    IP_FAR = "fraud_ip_far"
    INTEGRITY_FAILED = "fraud_integrity_failed"
    ATTESTATION_FAILED = "fraud_attestation_failed"
    NO_ATTESTATION = "fraud_no_attestation"
    TIMEZONE_MISMATCH = "fraud_timezone_mismatch"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def parse(cls, value: str) -> Union[FraudSignalCode, str]:
        """The matching member, or ``value`` unchanged when the code is one the SDK doesn't know yet."""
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
    externalProjectId: str
    """Only there when the geofence has a project and task id (and then so is ``externalTaskId``)."""
    externalTaskId: str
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
    isochroneComputedAt: Optional[str]
    """Isochrones: when the routing engine last computed the polygon (create, upsert or ``geofences.refresh``).
    ``None`` for circles and polygons, and for isochrones saved before this was recorded."""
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
    """Trip events: the trip's ``id``, ``externalId``, ``status``, ``mode``, destination, ``eta`` and ``metadata``;
    ``externalProjectId`` and ``externalTaskId`` when the trip has them; for a trip with stops also
    ``currentStopIndex`` and ``stopCount``."""
    location: Optional[Point]
    accuracy: Optional[float]
    confidence: Optional[int]
    duration: Optional[float]
    currentlyOperating: Optional[bool]
    verification: EventVerification
    verifiedAt: Optional[str]
    createdAt: str
    actualCreatedAt: str
    data: Optional[Dict[str, Any]]
    """Extra facts for some types. ``user.blocked`` and ``user.unblocked``: ``source`` (``rule``, ``api``,
    ``dashboard`` or ``expired``), ``blockedUntil``, and ``rule`` (1-based) for rule blocks
    (:class:`BlockEventData`). ``user.approaching_trip_stop``, ``user.arrived_at_trip_stop`` and the
    ``user.updated_trip`` of a skipped stop: ``stopIndex``, ``stopCount`` and ``stop`` (:class:`TripStopEventData`,
    :func:`trip_stop_data`). ``None`` otherwise."""


class FraudSignal(TypedDict, total=False):
    """A signal that fired on a fix."""

    code: str
    """One of :class:`FraudSignalCode`'s values, or a newer code."""
    weight: int
    """What it added to the score."""
    data: Dict[str, Any]
    """What the check saw, e.g. ``{"speedKmh": 4200}``."""


class FraudSignalRecord(FraudSignal, total=False):
    """A signal kept in the user's history (``fraud.list_signals``, ``fraud.get_user``)."""

    id: str
    """Pass as ``before`` to get the next (older) page."""
    userId: str
    deviceId: Optional[str]
    createdAt: str


class FraudNetwork(TypedDict, total=False):
    """What the network fraud signals learned about the end user's IP. The address itself is never stored or
    returned. ``None`` in its place when the signals didn't run (not turned on, not on the plan, no usable IP, or a
    private or reserved address)."""

    country: Optional[str]
    """The IP's country (ISO 3166-1 alpha-2), if known."""
    asn: Optional[int]
    """The IP's autonomous system number, if known."""
    asnOrg: Optional[str]
    """The organisation the AS belongs to, if known."""
    kinds: List[str]
    """Network kinds the IP falls in, e.g. ``tor`` or ``datacenter``."""


class FraudDevice(TypedDict, total=False):
    """The device's stored attestation verdict (Play Integrity on Android, App Attest on iOS). ``None`` in its place
    when the device has none (attestation is off for the project, or the device never attested)."""

    platform: str
    """``android`` or ``ios``."""
    verdict: str
    """``passed``, ``failed`` or ``unknown`` (or a newer value)."""
    attestedAt: str
    """When the verdict was given."""
    expiresAt: Optional[str]
    """When the verdict stops counting (the project's reuse window), or ``None`` for ``unknown``."""


class FraudInfo(TypedDict, total=False):
    """A user's fraud state as of their last fix."""

    passed: bool
    bypassed: bool
    blocked: bool
    blockedUntil: Optional[str]
    blockDescription: Optional[str]
    """The note given when the user was blocked."""
    mocked: bool
    jumped: bool
    inaccurate: bool
    countryNotAllowed: bool
    failureReasons: List[str]
    score: int
    """Risk score of the last fix: the weights of its signals added up, at most 100. Absent before the first scored fix."""
    level: str
    """One of :class:`FraudLevel`'s values (``low`` under 30, ``medium`` from 30, ``high`` from 70 by default)."""
    signals: List[FraudSignal]
    """What fired on the last fix."""
    network: Optional[FraudNetwork]
    """What the network signals learned about the last fix's IP, or ``None``."""
    device: Optional[FraudDevice]
    """The last fix's device and its attestation verdict, or ``None``."""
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
    """When the API last heard from the user (server time)."""
    recordedAt: Optional[str]
    """When the stored location was recorded: the fix's ``recordedAt`` (the time it arrived when it had none).
    ``None`` for a location stored before the API kept it; ``lastSeenAt`` held that time then."""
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
    """Your project id from ``trips.create``; ``None`` when the trip has none (and then so is ``externalTaskId``)."""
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
    stops: List[TripStop]
    """A trip started with ``stops`` only (a single-destination trip has neither this nor ``currentStopIndex``). In
    order; the last stop is the destination, so ``destination*``, ``status``, ``eta`` and ``delay`` are about it."""
    currentStopIndex: Optional[int]
    """The first stop still pending or approaching; ``None`` once every stop is reached or skipped."""


TripStopStatus = Literal["pending", "approaching", "arrived", "skipped"]


class TripStop(TypedDict, total=False):
    """One of a trip's stops."""

    index: int
    externalId: Optional[str]
    geofenceTag: Optional[str]
    """A geofence stop's geofence; ``None`` (with ``geofenceExternalId``) for a point stop."""
    geofenceExternalId: Optional[str]
    location: Point
    """A circle geofence's center, a point on another geofence, or the point given."""
    radius: Optional[float]
    """Point stops: meters from ``location`` that count as there. ``None`` for geofence stops."""
    metadata: Dict[str, Any]
    """Left out for publishable keys."""
    status: TripStopStatus
    approachingAt: Optional[str]
    arrivedAt: Optional[str]
    skippedAt: Optional[str]
    eta: Optional[TripEta]
    """The current stop only: minutes and meters from the user's last location."""


class TripStopEventData(TypedDict, total=False):
    """``data`` of ``user.approaching_trip_stop``, ``user.arrived_at_trip_stop`` and the ``user.updated_trip`` of a
    skipped stop."""

    stopIndex: int
    stopCount: int
    stop: TripStop


class BlockEventData(TypedDict, total=False):
    """``data`` of ``user.blocked`` and ``user.unblocked``."""

    source: Literal["rule", "api", "dashboard", "expired"]
    blockedUntil: Optional[str]
    rule: int
    """The 1-based number of the rule that blocked the user."""


def trip_stop_data(event: Mapping[str, Any]) -> Optional[TripStopEventData]:
    """The stop an event is about (``user.approaching_trip_stop``, ``user.arrived_at_trip_stop``, the
    ``user.updated_trip`` of a skipped stop), or ``None`` for other events. Takes a :class:`GeoEvent`."""
    data = event.get("data")
    if isinstance(data, Mapping) and "stopIndex" in data and isinstance(data.get("stop"), Mapping):
        return cast(TripStopEventData, data)
    return None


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
    """``id``, ``tag``, ``externalId``, ``description``, and ``externalProjectId`` / ``externalTaskId`` only when the
    geofence has them (as the batch check's references)."""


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


class FraudCheck(TypedDict, total=False):
    """How a fix would score. Nothing is stored and the user doesn't change."""

    passed: bool
    score: int
    level: str
    """One of :class:`FraudLevel`'s values, or a newer level."""
    signals: List[FraudSignal]
    failureReasons: List[str]
    blocked: bool
    bypassed: bool
    mocked: bool
    jumped: bool
    inaccurate: bool
    countryNotAllowed: bool
    wouldSuppressEvents: bool
    """A fraud rule would make this fix location-only (no geofence, place, region or beacon events)."""
    wouldBlock: bool
    """A fraud rule would block the user with this fix."""
    network: Optional[FraudNetwork]
    """What the network signals learned about the IP, or ``None``."""
    device: Optional[FraudDevice]
    """The device's attestation verdict, or ``None``."""


class FraudCheckResult(TypedDict, total=False):
    fraud: FraudCheck
    country: Optional[RegionRef]


class FraudChallenge(TypedDict, total=False):
    """A single-use nonce for one attestation, bound to the project, user, device and platform."""

    nonce: str
    """43 URL-safe base64 characters. Android: the Play Integrity request's nonce. iOS: the client data."""
    expiresAt: str
    """Five minutes after it was issued."""


class FraudAttestResult(TypedDict, total=False):
    """The verdict for the device. Only ``passed`` and ``failed`` are stored."""

    verdict: str
    """``passed``, ``failed`` or ``unknown`` (or a newer value)."""
    expiresAt: Optional[str]
    """When the verdict stops counting, or ``None`` for ``unknown``."""


class FraudUserResult(TypedDict, total=False):
    userId: str
    fraud: FraudInfo
    """The user's current fraud state."""
    signals: List[FraudSignalRecord]
    """Their latest signals (up to 50), newest first."""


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


# ---------------------------------------------------------------- hosted datasets

DatasetColumnType = Literal["text", "integer", "number", "boolean", "timestamp"]
DatasetGeometryType = Literal["Point", "LineString", "Polygon"]
DatasetImportMode = Literal["append", "upsert", "replace"]
DatasetImportStatus = Literal["queued", "running", "done", "failed"]

FeatureId = Union[str, int]
"""Your id for a feature, unique in its dataset: a string of 1-128 characters (not ``.`` or ``..``), or an integer."""

BBox = Tuple[float, float, float, float]
"""``(west, south, east, north)`` in WGS84 degrees."""


class DatasetColumn(TypedDict):
    name: str
    type: DatasetColumnType


DatasetTilesStatus = Literal["off", "live", "quarantined"]
"""A dataset's own tiles: ``off`` while ``tiles`` is off, ``live``, or ``quarantined`` while they're paused after
crashes of the tile server (they answer 503 ``source_quarantined`` until ``tilesQuarantinedUntil``)."""


class Dataset(TypedDict, total=False):
    id: str
    name: str
    """Lowercase letters, digits and ``_``; also the tile layer's name."""
    featuresUrl: str
    """This dataset's GeoJSON endpoint, ``.../v1/datasets/{name}/features`` (secret key)."""
    tiles: bool
    """Whether the dataset serves its own live vector tiles (off by default). Once on, any key of the project,
    publishable keys in browsers too, reads every column and feature id through them; a tileset serves only some
    columns."""
    tilesStatus: DatasetTilesStatus
    tilesStatusReason: Optional[str]
    """Why its tiles are quarantined, and until when; ``None`` otherwise."""
    tilesQuarantinedUntil: Optional[str]
    """ISO 8601 time the quarantine lifts; ``None`` unless ``tilesStatus`` is ``quarantined``."""
    tileJsonUrl: Optional[str]
    """Its own tiles' TileJSON (give a map this with a publishable key); ``None`` while ``tiles`` is off."""
    tileUrl: Optional[str]
    """``.../{z}/{x}/{y}.pbf``: one layer named after the dataset; ``None`` while ``tiles`` is off."""
    eventsUrl: Optional[str]
    """Its tiles' live update stream (server-sent events); ``None`` while ``tiles`` is off."""
    description: Optional[str]
    geometryType: Optional[DatasetGeometryType]
    """``None``: mixed geometry. Polygon datasets take MultiPolygons too, and so on."""
    columns: List[DatasetColumn]
    featureCount: int
    sizeBytes: int
    """Measured every 15 minutes."""
    bounds: Optional[List[float]]
    """``[west, south, east, north]``, measured every 15 minutes; ``None`` while empty or not measured yet."""
    createdAt: str
    updatedAt: str


class FeatureGeometry(TypedDict):
    """Any GeoJSON geometry in WGS84, ``[longitude, latitude]`` order."""

    type: str
    coordinates: List[Any]


class Feature(TypedDict, total=False):
    type: Literal["Feature"]
    id: FeatureId
    geometry: FeatureGeometry
    properties: Optional[Dict[str, Any]]
    """One value per column; columns it leaves out are ``None``."""


class _FeatureInputBase(TypedDict):
    id: FeatureId
    geometry: Mapping[str, Any]


class FeatureInput(_FeatureInputBase, total=False):
    """A feature to upsert. ``type: "Feature"`` is added for you."""

    type: Literal["Feature"]
    properties: Optional[Mapping[str, Any]]


class _FeaturePatchBase(TypedDict):
    id: FeatureId


class FeaturePatch(_FeaturePatchBase, total=False):
    """A change to a feature that's there (``write_features(patch=...)``): the properties it names are set (``None``
    clears one) and the rest kept; a ``geometry`` replaces the one there (it can't be removed)."""

    type: Literal["Feature"]
    geometry: Mapping[str, Any]
    properties: Mapping[str, Any]


class FeaturePage(TypedDict, total=False):
    type: Literal["FeatureCollection"]
    features: List[Feature]
    nextCursor: Optional[str]
    """Pass as ``cursor`` for the next page; ``None`` on the last one."""
    count: int
    """With ``count=True``: the features the bbox and filters match, whatever the cursor; at most 100,000."""
    countCapped: bool
    """With ``count=True``: the count stopped at 100,000, so there are at least that many."""


class FeatureCollection(TypedDict, total=False):
    """A whole dataset (or what the export's bbox and filters match), from ``datasets.export``."""

    type: Literal["FeatureCollection"]
    features: List[Feature]


class WriteFeaturesResult(TypedDict, total=False):
    inserted: int
    updated: int
    deleted: int


class DatasetImportResult(TypedDict, total=False):
    rowsIn: int
    inserted: int
    updated: int
    deleted: int
    skipped: int
    columnsAdded: List[str]


class DatasetImport(TypedDict, total=False):
    id: str
    dataset: str
    status: DatasetImportStatus
    mode: DatasetImportMode
    filename: str
    message: Optional[str]
    """GDAL's reason when it failed."""
    rowsIn: Optional[int]
    rowsWritten: Optional[int]
    result: Optional[DatasetImportResult]
    createdAt: str
    finishedAt: Optional[str]


# ---------------------------------------------------------------- elevation profiles


class ElevationProfilePoint(TypedDict, total=False):
    latitude: float
    longitude: float
    distance: float
    """Meters from the start of the line, along it."""
    elevation: Optional[float]
    """``None`` where there is no elevation data."""


class ElevationProfile(TypedDict, total=False):
    """``elevation_profile()``: samples along a line and their totals. Distances and ``length`` are always meters;
    ``units`` is the unit of the elevations, ``minElevation``, ``maxElevation``, ``ascent`` and ``descent``."""

    units: Literal["m", "ft"]
    length: float
    """The line's length in meters (great-circle)."""
    minElevation: Optional[float]
    """``None`` (as are the other totals) when no sample has data."""
    maxElevation: Optional[float]
    ascent: Optional[float]
    """Total climb, counting rises of 2 m or more between samples."""
    descent: Optional[float]
    elevations: List[ElevationProfilePoint]


# ---------------------------------------------------------------- isochrone refreshes

RefreshStopReason = Literal["rate_limited", "routing_unavailable", "time_limit"]


class ApiErrorBody(TypedDict, total=False):
    """An error as the API reports it inside a successful response."""

    code: str
    message: str


class RefreshedIsochrone(TypedDict, total=False):
    id: str
    tag: str
    externalId: str
    isochroneComputedAt: Optional[str]


class FailedIsochrone(TypedDict, total=False):
    id: str
    tag: str
    externalId: str
    error: ApiErrorBody
    """Why it failed (e.g. ``routing_unavailable``); it keeps its old polygon."""


class RefreshIsochronesResult(TypedDict, total=False):
    refreshed: List[RefreshedIsochrone]
    failed: List[FailedIsochrone]
    next: Optional[str]
    """Pass as ``after`` for the next page; ``None`` when there's nothing after this page."""
    stopped: Optional[RefreshStopReason]
    """Why the call stopped early: ``rate_limited`` (the key's rate limit or the project's 1,000 an hour),
    ``routing_unavailable`` (3 failures in a row) or ``time_limit`` (20 seconds). ``None`` if it didn't."""


# ---------------------------------------------------------------- trips with stops


class TripStopInput(TypedDict, total=False):
    """A stop for ``trips.create(stops=...)``: a geofence (``geofenceTag`` and ``geofenceExternalId``) or a point
    (``location``, a GeoJSON Point or a ``(latitude, longitude)`` pair, and ``radius`` in meters, 1-10,000, default
    100). ``externalId`` (yours) and ``metadata`` (up to 32 keys) are optional."""

    externalId: str
    geofenceTag: str
    geofenceExternalId: str
    location: Union[Point, LatLng, Mapping[str, Any]]
    radius: float
    metadata: Mapping[str, Any]


# ---------------------------------------------------------------- tilesets

DerivedPoints = Literal["centroid", "point_on_surface"]
TilesetStatus = Literal["draft", "provisioning", "building", "live", "paused", "failed"]
TilesetTilesStatus = Literal["live", "quarantined"]
TilesMode = Literal["built", "on_demand"]
"""How a tileset's tiles are made: ``built`` (pre-built into a file) or ``on_demand`` (drawn when first asked for)."""
TileBuildReason = Literal["first", "manual", "definition", "stale", "compact"]
"""``first`` (pre-built tiles turned on), ``manual`` (``tilesets.build``), ``definition`` (zooms or layers changed),
``stale`` (rebuilt after a pause), ``compact`` (MapSocket's own, to fold in many edits)."""
TileBuildStatus = Literal["queued", "running", "built", "swapping", "done", "failed", "canceled"]
"""Open: ``queued``, ``running``, ``built``, ``swapping``. Ended: ``done`` (served), ``failed``, ``canceled``."""


class TileBuild(TypedDict, total=False):
    """One build of a tileset's pre-built tiles."""

    id: str
    reason: TileBuildReason
    status: TileBuildStatus
    attempt: Optional[int]
    """Attempts so far (a build is retried after a crash, up to 3 times)."""
    step: Optional[str]
    """The builder's current step while it runs; ``None`` otherwise."""
    rows: Optional[int]
    """Rows read, tiles written and the file's size, as far as the build got; ``None`` before."""
    tiles: Optional[int]
    bytes: Optional[int]
    error: Optional[str]
    """Why it failed; ``None`` otherwise."""
    requestedAt: str
    startedAt: Optional[str]
    finishedAt: Optional[str]


class _HostedLayerInputBase(TypedDict):
    dataset: str


class HostedLayerInput(_HostedLayerInputBase, total=False):
    """A tileset layer: one of the project's hosted datasets.

    ``properties`` left out: the dataset's columns now, plus ``external_id``; ``[]``: none (features keep their ids).
    ``derivedPoints`` (polygon datasets) add ``{dataset}_centroids`` and ``{dataset}_labels`` point layers.
    """

    properties: Sequence[str]
    minZoom: int
    maxZoom: int
    simplifyTolerance: float
    derivedPoints: Sequence[DerivedPoints]


class TilesetLayer(TypedDict, total=False):
    dataset: str
    properties: List[str]
    allProperties: bool
    """Made with every column (``properties`` left out); ``properties`` is the list that gave then."""
    minZoom: Optional[int]
    maxZoom: Optional[int]
    simplifyTolerance: Optional[float]
    derivedPoints: List[DerivedPoints]


class Tileset(TypedDict, total=False):
    """A tileset over hosted datasets: vector tiles made on demand, following every write."""

    id: str
    name: str
    minZoom: int
    maxZoom: int
    layers: List[TilesetLayer]
    layerNames: List[str]
    """The layers its tiles carry, derived point layers included: a style's ``source-layer``."""
    attribution: Optional[str]
    description: Optional[str]
    status: TilesetStatus
    """``live`` once its worker is up; until then tiles answer 503."""
    statusMessage: Optional[str]
    tileJsonUrl: str
    """Give a map this with a publishable key (``?key=pk_live_…``)."""
    tileUrl: str
    eventsUrl: str
    tilesStatus: Optional[TilesetTilesStatus]
    """``live`` while it serves, ``quarantined`` while its tiles are paused after crashes of the tile server, ``None``
    while it isn't live (see ``status``)."""
    tilesStatusReason: Optional[str]
    """Why its tiles are quarantined, and until when; ``None`` otherwise."""
    tilesQuarantinedUntil: Optional[str]
    """ISO 8601 time the quarantine lifts; ``None`` unless ``tilesStatus`` is ``quarantined``."""
    lastUpdateAt: Optional[str]
    createdAt: str
    tilesMode: TilesMode
    """``built`` while pre-built tiles are on (``tilesets.update(name, tiles="built")``); ``on_demand`` otherwise."""
    build: Optional[TileBuild]
    """Its open build, or else its last one; ``None`` when it was never built."""
    builtAt: Optional[str]
    """When the file it serves was built; ``None`` while it's served on demand."""
    builtBytes: Optional[int]
    """The size of the file it serves; ``None`` while it's served on demand."""


class TilesetCreateResult(TypedDict, total=False):
    tileset: Tileset
    deployError: ApiErrorBody
    """Present when the tileset was made but its worker couldn't start: ``tilesets.deploy`` tries again."""


# ---------------------------------------------------------------- georeferenced maps

GeorefStatus = Literal["draft", "processing", "ready", "failed"]
GeorefTransform = Literal["polynomial1", "polynomial2", "tps"]
GeorefResampling = Literal["near", "bilinear", "cubic", "lanczos"]


class _GeorefGcpBase(TypedDict):
    id: str
    pixel: Sequence[float]
    """``[x, y]`` in the full-resolution image, origin at its top-left corner."""
    lngLat: Sequence[float]
    """``[longitude, latitude]``."""


class GeorefGcp(_GeorefGcpBase, total=False):
    """A ground control point: a pixel in the image and the coordinate it shows."""

    enabled: bool
    """Default ``True``; a disabled point is kept but not used in the fit."""


class GcpResidual(TypedDict, total=False):
    id: str
    meters: float
    """Meters on the ground between where the point says it is and where the fitted transform puts it."""


class GeorefFit(TypedDict, total=False):
    transform: GeorefTransform
    ok: bool
    """Enough enabled points to fit this transform."""
    needed: int
    residuals: List[GcpResidual]
    rmse: Optional[float]
    """Root mean square of the residuals, meters (0 for ``tps``, which passes through every point)."""


class GeorefMap(TypedDict, total=False):
    """A georeferenced image map."""

    id: str
    projectId: str
    name: str
    status: GeorefStatus
    """``draft`` until published; ``processing`` while it's warped and tiled; then ``ready`` or ``failed``."""
    statusMessage: Optional[str]
    """Progress while processing (``Queued``, ``Warping and tiling``), or why it failed."""
    width: int
    height: int
    imageUrl: str
    """The preview image (``georef.image``)."""
    previewScale: float
    """Preview width / image width: divide preview pixel coordinates by it for ``pixel`` values."""
    gcps: List[GeorefGcp]
    transform: GeorefTransform
    resampling: GeorefResampling
    cropPixels: Optional[List[List[float]]]
    fit: GeorefFit
    bounds: Optional[List[float]]
    """``[west, south, east, north]``, once published."""
    minZoom: Optional[int]
    maxZoom: Optional[int]
    tileJsonUrl: Optional[str]
    """Raster TileJSON, once published; needs a publishable key (``?key=pk_live_…``)."""
    tileUrl: Optional[str]
    downloadUrl: Optional[str]
    """The warped GeoTIFF (``georef.download``), once published."""
    publishedAt: Optional[str]
    createdAt: str
    updatedAt: str
