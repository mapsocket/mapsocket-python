from __future__ import annotations

from typing import List, Optional, Sequence, Union, cast

from .._core import DateLike, Request, path_segment, query
from ..types import EventType, EventVerification, GeoEvent
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncEvents", "Events"]

TypeFilter = Union[str, EventType, Sequence[Union[str, EventType]], None]


def _list(
    types: TypeFilter,
    user_id: Optional[str],
    geofence_tag: Optional[str],
    geofence_external_id: Optional[str],
    trip_id: Optional[str],
    verification: Optional[EventVerification],
    external_project_id: Optional[str],
    external_task_id: Optional[str],
    created_after: Optional[DateLike],
    created_before: Optional[DateLike],
    limit: Optional[int],
) -> Request:
    type_list = [types] if isinstance(types, str) else types
    params = query(
        {
            "types": [str(t.value if isinstance(t, EventType) else t) for t in type_list]
            if type_list
            else None,
            "userId": user_id,
            "geofenceTag": geofence_tag,
            "geofenceExternalId": geofence_external_id,
            "tripId": trip_id,
            "verification": verification,
            "externalProjectId": external_project_id,
            "externalTaskId": external_task_id,
            "createdAfter": created_after,
            "createdBefore": created_before,
            "limit": limit,
        }
    )
    return Request("GET", "/events", params=params, unwrap="events")


def _one(event_id: str) -> str:
    return f"/events/{path_segment(event_id)}"


class Events(SyncResource):
    """Events recorded by tracking and trips (secret key)."""

    def list(
        self,
        *,
        types: TypeFilter = None,
        user_id: Optional[str] = None,
        geofence_tag: Optional[str] = None,
        geofence_external_id: Optional[str] = None,
        trip_id: Optional[str] = None,
        verification: Optional[EventVerification] = None,
        external_project_id: Optional[str] = None,
        external_task_id: Optional[str] = None,
        created_after: Optional[DateLike] = None,
        created_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[GeoEvent]:
        """``GET /v1/events``, newest first. ``limit`` defaults to 100 (max 1000).

        There is no cursor: to page back, pass ``created_before`` = the oldest ``createdAt`` you have.

        ``trip_id``: one trip's events, by its MapSocket id (``trip["id"]``, not your ``externalId``).
        ``external_project_id`` / ``external_task_id``: events at a geofence, or on a trip, with your project and/or
        task id.
        """
        req = _list(
            types,
            user_id,
            geofence_tag,
            geofence_external_id,
            trip_id,
            verification,
            external_project_id,
            external_task_id,
            created_after,
            created_before,
            limit,
        )
        return cast(List[GeoEvent], self._t.send(req))

    def get(self, event_id: str) -> GeoEvent:
        """``GET /v1/events/{id}``."""
        return cast(GeoEvent, self._t.send(Request("GET", _one(event_id), unwrap="event")))

    def delete(self, event_id: str) -> None:
        """``DELETE /v1/events/{id}``."""
        self._t.send(Request("DELETE", _one(event_id)))

    def verify(self, event_id: str, verification: EventVerification) -> GeoEvent:
        """``POST /v1/events/{id}/verification``: mark the event ``accepted``, ``rejected`` or ``unverified``."""
        req = Request(
            "POST", _one(event_id) + "/verification", json={"verification": verification}, unwrap="event"
        )
        return cast(GeoEvent, self._t.send(req))


class AsyncEvents(AsyncResource):
    """Async version of :class:`Events`."""

    async def list(
        self,
        *,
        types: TypeFilter = None,
        user_id: Optional[str] = None,
        geofence_tag: Optional[str] = None,
        geofence_external_id: Optional[str] = None,
        trip_id: Optional[str] = None,
        verification: Optional[EventVerification] = None,
        external_project_id: Optional[str] = None,
        external_task_id: Optional[str] = None,
        created_after: Optional[DateLike] = None,
        created_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[GeoEvent]:
        req = _list(
            types,
            user_id,
            geofence_tag,
            geofence_external_id,
            trip_id,
            verification,
            external_project_id,
            external_task_id,
            created_after,
            created_before,
            limit,
        )
        return cast(List[GeoEvent], await self._t.send(req))

    async def get(self, event_id: str) -> GeoEvent:
        return cast(GeoEvent, await self._t.send(Request("GET", _one(event_id), unwrap="event")))

    async def delete(self, event_id: str) -> None:
        await self._t.send(Request("DELETE", _one(event_id)))

    async def verify(self, event_id: str, verification: EventVerification) -> GeoEvent:
        req = Request(
            "POST", _one(event_id) + "/verification", json={"verification": verification}, unwrap="event"
        )
        return cast(GeoEvent, await self._t.send(req))
