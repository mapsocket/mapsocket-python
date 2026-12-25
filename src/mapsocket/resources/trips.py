from __future__ import annotations

from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence, Union, cast

from .._core import NOT_GIVEN, DateLike, NotGiven, Request, compact, path_segment, query, to_point
from .._errors import MapSocketError
from ..types import TravelMode, Trip, TripResult, TripStatus, TripStopInput
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncTrips", "Trips"]

UpdatableTripStatus = Literal["started", "approaching", "arrived", "completed", "canceled"]


def _list(
    status: Union[TripStatus, Sequence[TripStatus], None],
    user_id: Optional[str],
    external_id: Optional[str],
    destination_geofence_tag: Optional[str],
    destination_geofence_external_id: Optional[str],
    external_project_id: Optional[str],
    external_task_id: Optional[str],
    delayed: Optional[bool],
    created_after: Optional[DateLike],
    created_before: Optional[DateLike],
    limit: Optional[int],
) -> Request:
    params = query(
        {
            "status": [status] if isinstance(status, str) else status,
            "userId": user_id,
            "externalId": external_id,
            "destinationGeofenceTag": destination_geofence_tag,
            "destinationGeofenceExternalId": destination_geofence_external_id,
            "externalProjectId": external_project_id,
            "externalTaskId": external_task_id,
            "delayed": True if delayed else None,
            "createdAfter": created_after,
            "createdBefore": created_before,
            "limit": limit,
        }
    )
    return Request("GET", "/trips", params=params, unwrap="trips")


def _create(
    external_id: str,
    user_id: str,
    mode: Union[TravelMode, NotGiven],
    destination_geofence_tag: Union[str, NotGiven],
    destination_geofence_external_id: Union[str, NotGiven],
    approaching_threshold: Union[int, NotGiven],
    scheduled_arrival_at: Union[DateLike, NotGiven],
    metadata: Union[Mapping[str, Any], NotGiven],
    external_project_id: Union[str, NotGiven, None],
    external_task_id: Union[str, NotGiven, None],
    stops: Union[Sequence[TripStopInput], NotGiven],
) -> Request:
    body = compact(
        {
            "externalId": external_id,
            "userId": user_id,
            "mode": mode,
            "destinationGeofenceTag": destination_geofence_tag,
            "destinationGeofenceExternalId": destination_geofence_external_id,
            "approachingThreshold": approaching_threshold,
            "scheduledArrivalAt": scheduled_arrival_at,
            "metadata": dict(metadata) if isinstance(metadata, Mapping) else metadata,
            "externalProjectId": external_project_id,
            "externalTaskId": external_task_id,
            "stops": [_stop(stop) for stop in stops] if not isinstance(stops, NotGiven) else stops,
        }
    )
    return Request("POST", "/trips", json=body)


def _stop(stop: TripStopInput) -> Dict[str, Any]:
    item: Dict[str, Any] = dict(stop)
    if "location" in item:
        item["location"] = to_point(item["location"])
    if isinstance(item.get("metadata"), Mapping):
        item["metadata"] = dict(item["metadata"])
    return item


def _skip_stop(trip_id: str, index: int) -> Request:
    if isinstance(index, bool) or not isinstance(index, int):
        raise MapSocketError(0, "invalid_request", f"index must be an int, got {index!r}")
    # Skipping twice would answer 400 (already skipped) for the stop the first attempt skipped.
    return Request("POST", f"/trips/{path_segment(trip_id)}/stops/{index}/skip", retry_unsafe=True)


def _update(
    trip_id: str,
    status: UpdatableTripStatus,
    mode: Union[TravelMode, NotGiven],
    destination_geofence_tag: Union[str, NotGiven],
    destination_geofence_external_id: Union[str, NotGiven],
    approaching_threshold: Union[int, NotGiven],
    scheduled_arrival_at: Union[DateLike, NotGiven, None],
    metadata: Union[Mapping[str, Any], NotGiven],
) -> Request:
    body = compact(
        {
            "status": status,
            "mode": mode,
            "destinationGeofenceTag": destination_geofence_tag,
            "destinationGeofenceExternalId": destination_geofence_external_id,
            "approachingThreshold": approaching_threshold,
            "scheduledArrivalAt": scheduled_arrival_at,
            "metadata": dict(metadata) if isinstance(metadata, Mapping) else metadata,
        }
    )
    return Request("PATCH", f"/trips/{path_segment(trip_id)}", json=body)


class Trips(SyncResource):
    """Trips: a tracked user travelling to a destination geofence (or through stops), with ETA and arrival
    events."""

    def list(
        self,
        *,
        status: Union[TripStatus, Sequence[TripStatus], None] = None,
        user_id: Optional[str] = None,
        external_id: Optional[str] = None,
        destination_geofence_tag: Optional[str] = None,
        destination_geofence_external_id: Optional[str] = None,
        external_project_id: Optional[str] = None,
        external_task_id: Optional[str] = None,
        delayed: Optional[bool] = None,
        created_after: Optional[DateLike] = None,
        created_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[Trip]:
        """``GET /v1/trips``, newest update first. ``limit`` defaults to 500 (max 1000).

        ``external_project_id`` / ``external_task_id``: only trips with your project and/or task id.
        """
        req = _list(
            status,
            user_id,
            external_id,
            destination_geofence_tag,
            destination_geofence_external_id,
            external_project_id,
            external_task_id,
            delayed,
            created_after,
            created_before,
            limit,
        )
        return cast(List[Trip], self._t.send(req))

    def create(
        self,
        *,
        external_id: str,
        user_id: str,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        destination_geofence_tag: Union[str, NotGiven] = NOT_GIVEN,
        destination_geofence_external_id: Union[str, NotGiven] = NOT_GIVEN,
        approaching_threshold: Union[int, NotGiven] = NOT_GIVEN,
        scheduled_arrival_at: Union[DateLike, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        external_project_id: Union[str, NotGiven, None] = NOT_GIVEN,
        external_task_id: Union[str, NotGiven, None] = NOT_GIVEN,
        stops: Union[Sequence[TripStopInput], NotGiven] = NOT_GIVEN,
    ) -> TripResult:
        """``POST /v1/trips``. Returns ``{"trip": ..., "events": [...]}`` (the ``user.started_trip`` event).

        ``stops`` (secret key; a publishable key gets 403 ``secret_key_required``): 1-25 stops in order, instead of
        ``destination_geofence_tag``/``destination_geofence_external_id``; the last one is the destination. Each is
        a geofence ``{"geofenceTag": ..., "geofenceExternalId": ...}`` or a point ``{"location": (lat, lng) or a
        GeoJSON Point, "radius": meters}`` (default 100), with optional ``externalId`` and ``metadata``. The trip
        then has ``stops`` and ``currentStopIndex``, and sends ``user.approaching_trip_stop`` and
        ``user.arrived_at_trip_stop`` as the user reaches each stop.

        ``external_project_id`` and ``external_task_id`` (secret key; a publishable key gets 403
        ``secret_key_required``): your own project and task ids, 1-128 characters each; set both or neither (default
        ``None``). A project + task pair can have one active trip: starting another user's
        trip for it while one is still active raises 409 ``task_taken`` (completed, canceled and expired trips
        don't count). The trip and its events carry them; ``trips.list`` and ``events.list`` filter by them.
        """
        req = _create(
            external_id,
            user_id,
            mode,
            destination_geofence_tag,
            destination_geofence_external_id,
            approaching_threshold,
            scheduled_arrival_at,
            metadata,
            external_project_id,
            external_task_id,
            stops,
        )
        return cast(TripResult, self._t.send(req))

    def get(self, trip_id: str) -> Trip:
        """``GET /v1/trips/{id}``: by MapSocket id or your externalId."""
        return cast(Trip, self._t.send(Request("GET", f"/trips/{path_segment(trip_id)}", unwrap="trip")))

    def update(
        self,
        trip_id: str,
        *,
        status: UpdatableTripStatus,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        destination_geofence_tag: Union[str, NotGiven] = NOT_GIVEN,
        destination_geofence_external_id: Union[str, NotGiven] = NOT_GIVEN,
        approaching_threshold: Union[int, NotGiven] = NOT_GIVEN,
        scheduled_arrival_at: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
    ) -> TripResult:
        """``PATCH /v1/trips/{id}``. ``status`` is required by the API; pass the current one to change other fields.

        ``scheduled_arrival_at=None`` clears the scheduled arrival. On a trip with stops, ``status="arrived"`` (secret
        key) reaches the last stop and skips the unfinished ones before it; the destination can't be changed.
        """
        req = _update(
            trip_id,
            status,
            mode,
            destination_geofence_tag,
            destination_geofence_external_id,
            approaching_threshold,
            scheduled_arrival_at,
            metadata,
        )
        return cast(TripResult, self._t.send(req))

    def skip_stop(self, trip_id: str, index: int) -> TripResult:
        """``POST /v1/trips/{id}/stops/{index}/skip`` (secret key): mark a pending or approaching stop ``skipped``
        (``index`` from 0). Skipping the current stop makes the next one current. Returns the trip and a
        ``user.updated_trip`` event with the stop in ``data``.

        400 for the last stop (complete or cancel the trip instead), a stop already reached or skipped, an ended trip
        or a trip without stops; 404 for no such stop; 409 ``trip_changed`` if the trip was restarted meanwhile.
        Retried only after 429 ``rate_limited``.
        """
        return cast(TripResult, self._t.send(_skip_stop(trip_id, index)))

    def delete(self, trip_id: str) -> None:
        """``DELETE /v1/trips/{id}``."""
        self._t.send(Request("DELETE", f"/trips/{path_segment(trip_id)}"))


class AsyncTrips(AsyncResource):
    """Async version of :class:`Trips`."""

    async def list(
        self,
        *,
        status: Union[TripStatus, Sequence[TripStatus], None] = None,
        user_id: Optional[str] = None,
        external_id: Optional[str] = None,
        destination_geofence_tag: Optional[str] = None,
        destination_geofence_external_id: Optional[str] = None,
        external_project_id: Optional[str] = None,
        external_task_id: Optional[str] = None,
        delayed: Optional[bool] = None,
        created_after: Optional[DateLike] = None,
        created_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[Trip]:
        req = _list(
            status,
            user_id,
            external_id,
            destination_geofence_tag,
            destination_geofence_external_id,
            external_project_id,
            external_task_id,
            delayed,
            created_after,
            created_before,
            limit,
        )
        return cast(List[Trip], await self._t.send(req))

    async def create(
        self,
        *,
        external_id: str,
        user_id: str,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        destination_geofence_tag: Union[str, NotGiven] = NOT_GIVEN,
        destination_geofence_external_id: Union[str, NotGiven] = NOT_GIVEN,
        approaching_threshold: Union[int, NotGiven] = NOT_GIVEN,
        scheduled_arrival_at: Union[DateLike, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        external_project_id: Union[str, NotGiven, None] = NOT_GIVEN,
        external_task_id: Union[str, NotGiven, None] = NOT_GIVEN,
        stops: Union[Sequence[TripStopInput], NotGiven] = NOT_GIVEN,
    ) -> TripResult:
        req = _create(
            external_id,
            user_id,
            mode,
            destination_geofence_tag,
            destination_geofence_external_id,
            approaching_threshold,
            scheduled_arrival_at,
            metadata,
            external_project_id,
            external_task_id,
            stops,
        )
        return cast(TripResult, await self._t.send(req))

    async def get(self, trip_id: str) -> Trip:
        return cast(
            Trip, await self._t.send(Request("GET", f"/trips/{path_segment(trip_id)}", unwrap="trip"))
        )

    async def update(
        self,
        trip_id: str,
        *,
        status: UpdatableTripStatus,
        mode: Union[TravelMode, NotGiven] = NOT_GIVEN,
        destination_geofence_tag: Union[str, NotGiven] = NOT_GIVEN,
        destination_geofence_external_id: Union[str, NotGiven] = NOT_GIVEN,
        approaching_threshold: Union[int, NotGiven] = NOT_GIVEN,
        scheduled_arrival_at: Union[DateLike, NotGiven, None] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
    ) -> TripResult:
        req = _update(
            trip_id,
            status,
            mode,
            destination_geofence_tag,
            destination_geofence_external_id,
            approaching_threshold,
            scheduled_arrival_at,
            metadata,
        )
        return cast(TripResult, await self._t.send(req))

    async def skip_stop(self, trip_id: str, index: int) -> TripResult:
        return cast(TripResult, await self._t.send(_skip_stop(trip_id, index)))

    async def delete(self, trip_id: str) -> None:
        await self._t.send(Request("DELETE", f"/trips/{path_segment(trip_id)}"))
