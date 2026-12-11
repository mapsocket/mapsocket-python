from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Union, cast

from .._core import NOT_GIVEN, DateLike, NotGiven, Request, compact, lat_lng, path_segment, query, to_point
from ..types import (
    CheckPoint,
    Geofence,
    GeofenceCheckResult,
    GeofenceType,
    ImportResult,
    LatLng,
    PointCheckResult,
    TrackedUser,
    TravelMode,
)
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncGeofences", "Geofences"]

PointLike = Union[LatLng, Mapping[str, Any]]
"""``(latitude, longitude)`` or a GeoJSON Point dict."""


def _geofence_body(
    *,
    type: GeofenceType,
    tag: Optional[str] = None,
    external_id: Optional[str] = None,
    center: Union[PointLike, NotGiven] = NOT_GIVEN,
    address: Union[str, NotGiven] = NOT_GIVEN,
    radius: Union[float, NotGiven] = NOT_GIVEN,
    geometry: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
    minutes: Union[int, NotGiven] = NOT_GIVEN,
    mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
    description: Union[str, NotGiven] = NOT_GIVEN,
    metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
    enabled: Union[bool, NotGiven] = NOT_GIVEN,
    dwell_threshold_minutes: Union[int, NotGiven, None] = NOT_GIVEN,
    user_ids: Union[Sequence[str], NotGiven] = NOT_GIVEN,
    ip: Union[Sequence[str], NotGiven] = NOT_GIVEN,
    stop_detection: Union[bool, NotGiven, None] = NOT_GIVEN,
    operating_hours: Union[Mapping[str, Sequence[Sequence[str]]], NotGiven, None] = NOT_GIVEN,
    timezone: Union[str, NotGiven, None] = NOT_GIVEN,
    disable_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
    delete_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
    external_project_id: Union[str, NotGiven, None] = NOT_GIVEN,
    external_task_id: Union[str, NotGiven, None] = NOT_GIVEN,
) -> Dict[str, Any]:
    body = compact(
        {
            "type": type,
            "address": address,
            "radius": radius,
            "geometry": dict(geometry) if isinstance(geometry, Mapping) else geometry,
            "minutes": minutes,
            "mode": mode,
            "description": description,
            "metadata": dict(metadata) if isinstance(metadata, Mapping) else metadata,
            "enabled": enabled,
            "dwellThresholdMinutes": dwell_threshold_minutes,
            "userIds": list(user_ids) if not isinstance(user_ids, NotGiven) else user_ids,
            "ip": list(ip) if not isinstance(ip, NotGiven) else ip,
            "stopDetection": stop_detection,
            "operatingHours": operating_hours,
            "timezone": timezone,
            "disableAfter": disable_after,
            "deleteAfter": delete_after,
            "externalProjectId": external_project_id,
            "externalTaskId": external_task_id,
        }
    )
    if not isinstance(center, NotGiven):
        body["center"] = to_point(center)
    if tag is not None:
        body["tag"] = tag
    if external_id is not None:
        body["externalId"] = external_id
    return body


def _list(
    tag: Optional[str],
    external_id: Optional[str],
    external_project_id: Optional[str],
    external_task_id: Optional[str],
    q: Optional[str],
    metadata: Optional[Mapping[str, str]],
    created_after: Optional[DateLike],
    created_before: Optional[DateLike],
    updated_after: Optional[DateLike],
    updated_before: Optional[DateLike],
    limit: Optional[int],
) -> Request:
    params = query(
        {
            "tag": tag,
            "externalId": external_id,
            "externalProjectId": external_project_id,
            "externalTaskId": external_task_id,
            "q": q,
            "createdAfter": created_after,
            "createdBefore": created_before,
            "updatedAfter": updated_after,
            "updatedBefore": updated_before,
            "limit": limit,
        }
    )
    for key, value in (metadata or {}).items():
        params[f"metadata[{key}]"] = str(value)
    return Request("GET", "/geofences", params=params, unwrap="geofences")


def _one(tag: str, external_id: str) -> str:
    return f"/geofences/{path_segment(tag)}/{path_segment(external_id)}"


def _import_geojson(
    feature_collection: Mapping[str, Any],
    tag: Optional[str],
    tag_property: Optional[str],
    external_id_property: Optional[str],
    description_property: Optional[str],
) -> Request:
    body: Dict[str, Any] = {"featureCollection": dict(feature_collection)}
    for key, value in (
        ("tag", tag),
        ("tagProperty", tag_property),
        ("externalIdProperty", external_id_property),
        ("descriptionProperty", description_property),
    ):
        if value is not None:
            body[key] = value
    return Request("POST", "/geofences/import", json=body)


def _search(
    latitude: float,
    longitude: float,
    radius: Optional[float],
    tags: Optional[Sequence[str]],
    limit: Optional[int],
) -> Request:
    params = query({"near": lat_lng(latitude, longitude), "radius": radius, "tags": tags, "limit": limit})
    return Request("GET", "/search/geofences", params=params, unwrap="geofences")


def _check(points: Sequence[Union[CheckPoint, LatLng]], tag: Optional[str]) -> Request:
    items: List[Dict[str, Any]] = []
    for p in points:
        if isinstance(p, Mapping):
            items.append(dict(p))
        else:
            lat, lng = p
            items.append({"latitude": lat, "longitude": lng})
    body: Dict[str, Any] = {"points": items}
    if tag is not None:
        body["tag"] = tag
    return Request("POST", "/geofences/check", json=body, unwrap="results")


def _check_point(tag: str, external_id: str, latitude: float, longitude: float) -> Request:
    return Request(
        "GET", _one(tag, external_id) + "/check", params={"coordinates": lat_lng(latitude, longitude)}
    )


def _users(tag: str, external_id: str, limit: Optional[int]) -> Request:
    return Request("GET", _one(tag, external_id) + "/users", params=query({"limit": limit}), unwrap="users")


class Geofences(SyncResource):
    """Geofences: CRUD (secret key), bulk import, searches and point checks."""

    def list(
        self,
        *,
        tag: Optional[str] = None,
        external_id: Optional[str] = None,
        external_project_id: Optional[str] = None,
        external_task_id: Optional[str] = None,
        q: Optional[str] = None,
        metadata: Optional[Mapping[str, str]] = None,
        created_after: Optional[DateLike] = None,
        created_before: Optional[DateLike] = None,
        updated_after: Optional[DateLike] = None,
        updated_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[Geofence]:
        """``GET /v1/geofences``, newest update first. ``limit`` defaults to 100 (max 1000).

        ``metadata={"region": "north"}`` filters on metadata values; ``q`` searches description and externalId.
        """
        req = _list(
            tag,
            external_id,
            external_project_id,
            external_task_id,
            q,
            metadata,
            created_after,
            created_before,
            updated_after,
            updated_before,
            limit,
        )
        return cast(List[Geofence], self._t.send(req))

    def create(
        self,
        *,
        tag: str,
        external_id: str,
        type: GeofenceType,
        center: Union[PointLike, NotGiven] = NOT_GIVEN,
        address: Union[str, NotGiven] = NOT_GIVEN,
        radius: Union[float, NotGiven] = NOT_GIVEN,
        geometry: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        minutes: Union[int, NotGiven] = NOT_GIVEN,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        dwell_threshold_minutes: Union[int, NotGiven, None] = NOT_GIVEN,
        user_ids: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        ip: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        stop_detection: Union[bool, NotGiven, None] = NOT_GIVEN,
        operating_hours: Union[Mapping[str, Sequence[Sequence[str]]], NotGiven, None] = NOT_GIVEN,
        timezone: Union[str, NotGiven, None] = NOT_GIVEN,
        disable_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        delete_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        external_project_id: Union[str, NotGiven, None] = NOT_GIVEN,
        external_task_id: Union[str, NotGiven, None] = NOT_GIVEN,
    ) -> Geofence:
        """``POST /v1/geofences``.

        ``type="circle"``: ``center`` (``(lat, lng)`` or a GeoJSON Point) or ``address``, plus ``radius`` in meters.
        ``type="polygon"``: ``geometry`` (GeoJSON Polygon or MultiPolygon).
        ``type="isochrone"``: ``center`` or ``address``, plus ``minutes`` and ``mode``.
        """
        body = _geofence_body(
            tag=tag,
            external_id=external_id,
            type=type,
            center=center,
            address=address,
            radius=radius,
            geometry=geometry,
            minutes=minutes,
            mode=mode,
            description=description,
            metadata=metadata,
            enabled=enabled,
            dwell_threshold_minutes=dwell_threshold_minutes,
            user_ids=user_ids,
            ip=ip,
            stop_detection=stop_detection,
            operating_hours=operating_hours,
            timezone=timezone,
            disable_after=disable_after,
            delete_after=delete_after,
            external_project_id=external_project_id,
            external_task_id=external_task_id,
        )
        return cast(Geofence, self._t.send(Request("POST", "/geofences", json=body, unwrap="geofence")))

    def get(self, tag: str, external_id: str) -> Geofence:
        """``GET /v1/geofences/{tag}/{externalId}``."""
        return cast(Geofence, self._t.send(Request("GET", _one(tag, external_id), unwrap="geofence")))

    def upsert(
        self,
        tag: str,
        external_id: str,
        *,
        type: GeofenceType,
        center: Union[PointLike, NotGiven] = NOT_GIVEN,
        address: Union[str, NotGiven] = NOT_GIVEN,
        radius: Union[float, NotGiven] = NOT_GIVEN,
        geometry: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        minutes: Union[int, NotGiven] = NOT_GIVEN,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        dwell_threshold_minutes: Union[int, NotGiven, None] = NOT_GIVEN,
        user_ids: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        ip: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        stop_detection: Union[bool, NotGiven, None] = NOT_GIVEN,
        operating_hours: Union[Mapping[str, Sequence[Sequence[str]]], NotGiven, None] = NOT_GIVEN,
        timezone: Union[str, NotGiven, None] = NOT_GIVEN,
        disable_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        delete_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        external_project_id: Union[str, NotGiven, None] = NOT_GIVEN,
        external_task_id: Union[str, NotGiven, None] = NOT_GIVEN,
    ) -> Geofence:
        """``PUT /v1/geofences/{tag}/{externalId}``: create, or replace the whole geofence.

        Takes the same fields as :meth:`create`; fields left out return to their defaults.
        """
        body = _geofence_body(
            type=type,
            center=center,
            address=address,
            radius=radius,
            geometry=geometry,
            minutes=minutes,
            mode=mode,
            description=description,
            metadata=metadata,
            enabled=enabled,
            dwell_threshold_minutes=dwell_threshold_minutes,
            user_ids=user_ids,
            ip=ip,
            stop_detection=stop_detection,
            operating_hours=operating_hours,
            timezone=timezone,
            disable_after=disable_after,
            delete_after=delete_after,
            external_project_id=external_project_id,
            external_task_id=external_task_id,
        )
        return cast(
            Geofence, self._t.send(Request("PUT", _one(tag, external_id), json=body, unwrap="geofence"))
        )

    def delete(self, tag: str, external_id: str) -> None:
        """``DELETE /v1/geofences/{tag}/{externalId}``."""
        self._t.send(Request("DELETE", _one(tag, external_id)))

    def import_geojson(
        self,
        feature_collection: Mapping[str, Any],
        *,
        tag: Optional[str] = None,
        tag_property: Optional[str] = None,
        external_id_property: Optional[str] = None,
        description_property: Optional[str] = None,
    ) -> ImportResult:
        """``POST /v1/geofences/import`` with a GeoJSON FeatureCollection (1-10,000 features)."""
        req = _import_geojson(
            feature_collection, tag, tag_property, external_id_property, description_property
        )
        return cast(ImportResult, self._t.send(req))

    def import_csv(self, csv: str) -> ImportResult:
        """``POST /v1/geofences/import`` with CSV text (a header row, then one geofence per row)."""
        req = Request("POST", "/geofences/import", content=csv, content_type="text/csv")
        return cast(ImportResult, self._t.send(req))

    def search(
        self,
        latitude: float,
        longitude: float,
        *,
        radius: Optional[float] = None,
        tags: Optional[Sequence[str]] = None,
        limit: Optional[int] = None,
    ) -> List[Geofence]:
        """``GET /v1/search/geofences``: geofences near a point, nearest first, each with ``distance``.

        ``radius`` in meters (default 1000, max 50,000); ``limit`` default 50 (max 100). Works with a publishable key.
        """
        return cast(List[Geofence], self._t.send(_search(latitude, longitude, radius, tags, limit)))

    def check(
        self, points: Sequence[Union[CheckPoint, LatLng]], *, tag: Optional[str] = None
    ) -> List[PointCheckResult]:
        """``POST /v1/geofences/check``: which geofences contain each point (1-1000 points). Records nothing.

        Points are ``(lat, lng)`` pairs or ``{"id": ..., "latitude": ..., "longitude": ...}`` dicts.
        """
        return cast(List[PointCheckResult], self._t.send(_check(points, tag)))

    def check_point(
        self, tag: str, external_id: str, latitude: float, longitude: float
    ) -> GeofenceCheckResult:
        """``GET /v1/geofences/{tag}/{externalId}/check``: is the point inside this geofence, and how far."""
        return cast(GeofenceCheckResult, self._t.send(_check_point(tag, external_id, latitude, longitude)))

    def list_users(self, tag: str, external_id: str, *, limit: Optional[int] = None) -> List[TrackedUser]:
        """``GET /v1/geofences/{tag}/{externalId}/users``: users currently inside the geofence."""
        return cast(List[TrackedUser], self._t.send(_users(tag, external_id, limit)))


class AsyncGeofences(AsyncResource):
    """Async version of :class:`Geofences`."""

    async def list(
        self,
        *,
        tag: Optional[str] = None,
        external_id: Optional[str] = None,
        external_project_id: Optional[str] = None,
        external_task_id: Optional[str] = None,
        q: Optional[str] = None,
        metadata: Optional[Mapping[str, str]] = None,
        created_after: Optional[DateLike] = None,
        created_before: Optional[DateLike] = None,
        updated_after: Optional[DateLike] = None,
        updated_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[Geofence]:
        req = _list(
            tag,
            external_id,
            external_project_id,
            external_task_id,
            q,
            metadata,
            created_after,
            created_before,
            updated_after,
            updated_before,
            limit,
        )
        return cast(List[Geofence], await self._t.send(req))

    async def create(
        self,
        *,
        tag: str,
        external_id: str,
        type: GeofenceType,
        center: Union[PointLike, NotGiven] = NOT_GIVEN,
        address: Union[str, NotGiven] = NOT_GIVEN,
        radius: Union[float, NotGiven] = NOT_GIVEN,
        geometry: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        minutes: Union[int, NotGiven] = NOT_GIVEN,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        dwell_threshold_minutes: Union[int, NotGiven, None] = NOT_GIVEN,
        user_ids: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        ip: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        stop_detection: Union[bool, NotGiven, None] = NOT_GIVEN,
        operating_hours: Union[Mapping[str, Sequence[Sequence[str]]], NotGiven, None] = NOT_GIVEN,
        timezone: Union[str, NotGiven, None] = NOT_GIVEN,
        disable_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        delete_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        external_project_id: Union[str, NotGiven, None] = NOT_GIVEN,
        external_task_id: Union[str, NotGiven, None] = NOT_GIVEN,
    ) -> Geofence:
        body = _geofence_body(
            tag=tag,
            external_id=external_id,
            type=type,
            center=center,
            address=address,
            radius=radius,
            geometry=geometry,
            minutes=minutes,
            mode=mode,
            description=description,
            metadata=metadata,
            enabled=enabled,
            dwell_threshold_minutes=dwell_threshold_minutes,
            user_ids=user_ids,
            ip=ip,
            stop_detection=stop_detection,
            operating_hours=operating_hours,
            timezone=timezone,
            disable_after=disable_after,
            delete_after=delete_after,
            external_project_id=external_project_id,
            external_task_id=external_task_id,
        )
        return cast(Geofence, await self._t.send(Request("POST", "/geofences", json=body, unwrap="geofence")))

    async def get(self, tag: str, external_id: str) -> Geofence:
        return cast(Geofence, await self._t.send(Request("GET", _one(tag, external_id), unwrap="geofence")))

    async def upsert(
        self,
        tag: str,
        external_id: str,
        *,
        type: GeofenceType,
        center: Union[PointLike, NotGiven] = NOT_GIVEN,
        address: Union[str, NotGiven] = NOT_GIVEN,
        radius: Union[float, NotGiven] = NOT_GIVEN,
        geometry: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        minutes: Union[int, NotGiven] = NOT_GIVEN,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        dwell_threshold_minutes: Union[int, NotGiven, None] = NOT_GIVEN,
        user_ids: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        ip: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        stop_detection: Union[bool, NotGiven, None] = NOT_GIVEN,
        operating_hours: Union[Mapping[str, Sequence[Sequence[str]]], NotGiven, None] = NOT_GIVEN,
        timezone: Union[str, NotGiven, None] = NOT_GIVEN,
        disable_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        delete_after: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        external_project_id: Union[str, NotGiven, None] = NOT_GIVEN,
        external_task_id: Union[str, NotGiven, None] = NOT_GIVEN,
    ) -> Geofence:
        body = _geofence_body(
            type=type,
            center=center,
            address=address,
            radius=radius,
            geometry=geometry,
            minutes=minutes,
            mode=mode,
            description=description,
            metadata=metadata,
            enabled=enabled,
            dwell_threshold_minutes=dwell_threshold_minutes,
            user_ids=user_ids,
            ip=ip,
            stop_detection=stop_detection,
            operating_hours=operating_hours,
            timezone=timezone,
            disable_after=disable_after,
            delete_after=delete_after,
            external_project_id=external_project_id,
            external_task_id=external_task_id,
        )
        return cast(
            Geofence, await self._t.send(Request("PUT", _one(tag, external_id), json=body, unwrap="geofence"))
        )

    async def delete(self, tag: str, external_id: str) -> None:
        await self._t.send(Request("DELETE", _one(tag, external_id)))

    async def import_geojson(
        self,
        feature_collection: Mapping[str, Any],
        *,
        tag: Optional[str] = None,
        tag_property: Optional[str] = None,
        external_id_property: Optional[str] = None,
        description_property: Optional[str] = None,
    ) -> ImportResult:
        req = _import_geojson(
            feature_collection, tag, tag_property, external_id_property, description_property
        )
        return cast(ImportResult, await self._t.send(req))

    async def import_csv(self, csv: str) -> ImportResult:
        req = Request("POST", "/geofences/import", content=csv, content_type="text/csv")
        return cast(ImportResult, await self._t.send(req))

    async def search(
        self,
        latitude: float,
        longitude: float,
        *,
        radius: Optional[float] = None,
        tags: Optional[Sequence[str]] = None,
        limit: Optional[int] = None,
    ) -> List[Geofence]:
        return cast(List[Geofence], await self._t.send(_search(latitude, longitude, radius, tags, limit)))

    async def check(
        self, points: Sequence[Union[CheckPoint, LatLng]], *, tag: Optional[str] = None
    ) -> List[PointCheckResult]:
        return cast(List[PointCheckResult], await self._t.send(_check(points, tag)))

    async def check_point(
        self, tag: str, external_id: str, latitude: float, longitude: float
    ) -> GeofenceCheckResult:
        return cast(
            GeofenceCheckResult, await self._t.send(_check_point(tag, external_id, latitude, longitude))
        )

    async def list_users(
        self, tag: str, external_id: str, *, limit: Optional[int] = None
    ) -> List[TrackedUser]:
        return cast(List[TrackedUser], await self._t.send(_users(tag, external_id, limit)))
