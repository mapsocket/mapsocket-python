from __future__ import annotations

from typing import List, Optional, cast

from .._core import DateLike, Request, lat_lng, path_segment, query
from ..types import TrackedUser
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncUsers", "Users"]


def _list(
    q: Optional[str],
    updated_after: Optional[DateLike],
    updated_before: Optional[DateLike],
    limit: Optional[int],
) -> Request:
    params = query({"q": q, "updatedAfter": updated_after, "updatedBefore": updated_before, "limit": limit})
    return Request("GET", "/users", params=params, unwrap="users")


def _search(
    latitude: float,
    longitude: float,
    radius: Optional[float],
    updated_after: Optional[DateLike],
    limit: Optional[int],
) -> Request:
    params = query(
        {
            "near": lat_lng(latitude, longitude),
            "radius": radius,
            "updatedAfter": updated_after,
            "limit": limit,
        }
    )
    return Request("GET", "/search/users", params=params, unwrap="users")


def _one(user_id: str) -> str:
    return f"/users/{path_segment(user_id)}"


class Users(SyncResource):
    """Tracked users (secret key)."""

    def list(
        self,
        *,
        q: Optional[str] = None,
        updated_after: Optional[DateLike] = None,
        updated_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[TrackedUser]:
        """``GET /v1/users``, most recently updated first. ``q`` searches userId and description.

        ``limit`` defaults to 100 (max 1000). To page back, pass ``updated_before`` = the oldest ``updatedAt``.
        """
        return cast(List[TrackedUser], self._t.send(_list(q, updated_after, updated_before, limit)))

    def get(self, user_id: str) -> TrackedUser:
        """``GET /v1/users/{userId}``."""
        return cast(TrackedUser, self._t.send(Request("GET", _one(user_id), unwrap="user")))

    def delete(self, user_id: str) -> None:
        """``DELETE /v1/users/{userId}``: removes the user with their events and trips (privacy requests)."""
        self._t.send(Request("DELETE", _one(user_id)))

    def search(
        self,
        latitude: float,
        longitude: float,
        *,
        radius: Optional[float] = None,
        updated_after: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[TrackedUser]:
        """``GET /v1/search/users``: users near a point, nearest first, each with ``distance``.

        ``radius`` in meters (default 1000, max 50,000). Only users seen since ``updated_after`` (default: 7 days ago).
        """
        return cast(
            List[TrackedUser], self._t.send(_search(latitude, longitude, radius, updated_after, limit))
        )


class AsyncUsers(AsyncResource):
    """Async version of :class:`Users`."""

    async def list(
        self,
        *,
        q: Optional[str] = None,
        updated_after: Optional[DateLike] = None,
        updated_before: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[TrackedUser]:
        return cast(List[TrackedUser], await self._t.send(_list(q, updated_after, updated_before, limit)))

    async def get(self, user_id: str) -> TrackedUser:
        return cast(TrackedUser, await self._t.send(Request("GET", _one(user_id), unwrap="user")))

    async def delete(self, user_id: str) -> None:
        await self._t.send(Request("DELETE", _one(user_id)))

    async def search(
        self,
        latitude: float,
        longitude: float,
        *,
        radius: Optional[float] = None,
        updated_after: Optional[DateLike] = None,
        limit: Optional[int] = None,
    ) -> List[TrackedUser]:
        return cast(
            List[TrackedUser], await self._t.send(_search(latitude, longitude, radius, updated_after, limit))
        )
