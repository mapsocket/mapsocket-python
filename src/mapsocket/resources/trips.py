from __future__ import annotations

from typing import Any, List, Literal, Mapping, Optional, Sequence, Union, cast

from .._core import NOT_GIVEN, DateLike, NotGiven, Request, compact, path_segment, query
from ..types import TravelMode, Trip, TripResult, TripStatus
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
        }
    )
    return Request("POST", "/trips", json=body)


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
    """Trips: a tracked user travelling to a destination geofence, with ETA and arrival events."""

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
        """``GET /v1/trips``, newest update first. ``limit`` defaults to 500 (max 1000)."""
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
    ) -> TripResult:
        """``POST /v1/trips``. Returns ``{"trip": ..., "events": [...]}`` (the ``user.started_trip`` event)."""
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

        ``scheduled_arrival_at=None`` clears the scheduled arrival.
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

    async def delete(self, trip_id: str) -> None:
        await self._t.send(Request("DELETE", f"/trips/{path_segment(trip_id)}"))
