from __future__ import annotations

from typing import Any, List, Mapping, Optional, Sequence, Union, cast

from .._core import NOT_GIVEN, NotGiven, Request, compact, path_segment, query, to_point
from ..types import Chain, LatLng, Place
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncPlaces", "Places"]


def _create(
    name: str,
    geometry: Union[LatLng, Mapping[str, Any]],
    categories: Union[Sequence[str], NotGiven],
    chain: Union[Chain, Mapping[str, str], NotGiven, None],
    external_id: Union[str, NotGiven],
    metadata: Union[Mapping[str, Any], NotGiven],
) -> Request:
    body = compact(
        {
            "name": name,
            "geometry": to_point(geometry),
            "categories": list(categories) if not isinstance(categories, NotGiven) else categories,
            "chain": dict(chain) if isinstance(chain, Mapping) else chain,
            "externalId": external_id,
            "metadata": dict(metadata) if isinstance(metadata, Mapping) else metadata,
        }
    )
    return Request("POST", "/places", json=body, unwrap="place")


class Places(SyncResource):
    """Your project's custom places (secret key). Public places are searched with ``client.search_places()``."""

    def list(self, *, limit: Optional[int] = None) -> List[Place]:
        """``GET /v1/places``, most recently updated first. ``limit`` defaults to 100 (max 1000)."""
        return cast(
            List[Place],
            self._t.send(Request("GET", "/places", params=query({"limit": limit}), unwrap="places")),
        )

    def create(
        self,
        *,
        name: str,
        geometry: Union[LatLng, Mapping[str, Any]],
        categories: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        chain: Union[Chain, Mapping[str, str], NotGiven, None] = NOT_GIVEN,
        external_id: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
    ) -> Place:
        """``POST /v1/places``. ``geometry`` is ``(lat, lng)`` or a GeoJSON Point, Polygon or MultiPolygon.

        With an ``external_id`` that already exists, the place is updated.
        """
        return cast(Place, self._t.send(_create(name, geometry, categories, chain, external_id, metadata)))

    def delete(self, place_id: str) -> None:
        """``DELETE /v1/places/{id}``: by MapSocket id or your externalId."""
        self._t.send(Request("DELETE", f"/places/{path_segment(place_id)}"))


class AsyncPlaces(AsyncResource):
    """Async version of :class:`Places`."""

    async def list(self, *, limit: Optional[int] = None) -> List[Place]:
        req = Request("GET", "/places", params=query({"limit": limit}), unwrap="places")
        return cast(List[Place], await self._t.send(req))

    async def create(
        self,
        *,
        name: str,
        geometry: Union[LatLng, Mapping[str, Any]],
        categories: Union[Sequence[str], NotGiven] = NOT_GIVEN,
        chain: Union[Chain, Mapping[str, str], NotGiven, None] = NOT_GIVEN,
        external_id: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
    ) -> Place:
        return cast(
            Place, await self._t.send(_create(name, geometry, categories, chain, external_id, metadata))
        )

    async def delete(self, place_id: str) -> None:
        await self._t.send(Request("DELETE", f"/places/{path_segment(place_id)}"))
