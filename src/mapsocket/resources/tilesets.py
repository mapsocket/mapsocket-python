from __future__ import annotations

from typing import Any, Dict, List, Sequence, Union, cast

from .._core import NOT_GIVEN, NotGiven, Request, compact, path_segment
from ..types import HostedLayerInput, Tileset, TilesetCreateResult
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncTilesets", "Tilesets"]


def _ts(name: str) -> str:
    return f"/tilesets/{path_segment(name)}"


def _layers(layers: Union[Sequence[HostedLayerInput], NotGiven]) -> Union[List[Dict[str, Any]], NotGiven]:
    if isinstance(layers, NotGiven):
        return layers
    out: List[Dict[str, Any]] = []
    for layer in layers:
        item: Dict[str, Any] = dict(layer)
        for key in ("properties", "derivedPoints"):
            if key in item and item[key] is not None:
                item[key] = list(item[key])
        out.append(item)
    return out


def _create(
    name: str,
    layers: Sequence[HostedLayerInput],
    min_zoom: Union[int, NotGiven],
    max_zoom: Union[int, NotGiven],
    attribution: Union[str, NotGiven],
    description: Union[str, NotGiven],
) -> Request:
    body = compact(
        {
            "name": name,
            "minZoom": min_zoom,
            "maxZoom": max_zoom,
            "layers": _layers(layers),
            "attribution": attribution,
            "description": description,
        }
    )
    # A create sent twice would answer 409 conflict for the tileset the first attempt made.
    return Request("POST", "/tilesets", json=body, retry_unsafe=True)


def _update(
    name: str,
    min_zoom: Union[int, NotGiven],
    max_zoom: Union[int, NotGiven],
    layers: Union[Sequence[HostedLayerInput], NotGiven],
    attribution: Union[str, NotGiven, None],
    description: Union[str, NotGiven, None],
) -> Request:
    body = compact(
        {
            "minZoom": min_zoom,
            "maxZoom": max_zoom,
            "layers": _layers(layers),
            "attribution": attribution,
            "description": description,
        }
    )
    return Request("PATCH", _ts(name), json=body, unwrap="tileset")


def _result(body: Any) -> TilesetCreateResult:
    return cast(TilesetCreateResult, body if isinstance(body, dict) else {})


class Tilesets(SyncResource):
    """Tilesets over hosted datasets (secret key): vector tiles made when they're first asked for, following every
    write. Named in paths. Tile sources over your own database (Enterprise) stay in the dashboard: by name they
    answer 400 ``dashboard_only``, and ``list`` leaves them out."""

    def list(self) -> List[Tileset]:
        """``GET /v1/tilesets``, oldest first."""
        return cast(List[Tileset], self._t.send(Request("GET", "/tilesets", unwrap="tilesets")) or [])

    def create(
        self,
        *,
        name: str,
        layers: Sequence[HostedLayerInput],
        min_zoom: Union[int, NotGiven] = NOT_GIVEN,
        max_zoom: Union[int, NotGiven] = NOT_GIVEN,
        attribution: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
    ) -> TilesetCreateResult:
        """``POST /v1/tilesets``: make a tileset and start it. Returns ``{"tileset": ..., "deployError"?: ...}``.

        ``layers``: at least one, ``{"dataset": "stores", "properties": [...], "minZoom": ..., "maxZoom": ...,
        "simplifyTolerance": ..., "derivedPoints": ["centroid", "point_on_surface"]}``; at most 20 per tileset,
        derived ones included. ``min_zoom`` defaults to 0, ``max_zoom`` to 14.

        When the worker can't start, the tileset is still made: its ``status``/``statusMessage`` say why,
        ``deployError`` (``{"code", "message"}``) is in the result, and :meth:`deploy` tries again. A taken name is
        409 ``conflict``; over the plan's tilesets or layers, 402 ``plan_limit``. Retried only after 429
        ``rate_limited``.
        """
        req = _create(name, layers, min_zoom, max_zoom, attribution, description)
        return _result(self._t.send(req))

    def get(self, name: str) -> Tileset:
        """``GET /v1/tilesets/{name}``."""
        return cast(Tileset, self._t.send(Request("GET", _ts(name), unwrap="tileset")))

    def update(
        self,
        name: str,
        *,
        min_zoom: Union[int, NotGiven] = NOT_GIVEN,
        max_zoom: Union[int, NotGiven] = NOT_GIVEN,
        layers: Union[Sequence[HostedLayerInput], NotGiven] = NOT_GIVEN,
        attribution: Union[str, NotGiven, None] = NOT_GIVEN,
        description: Union[str, NotGiven, None] = NOT_GIVEN,
    ) -> Tileset:
        """``PATCH /v1/tilesets/{name}``: what you leave out stays; ``None`` clears ``attribution`` or
        ``description``. ``layers`` replaces the whole list.

        New layers reach a running tileset by restarting its worker (with empty tiles). If that can't happen yet the
        change is saved anyway and this raises ``MapSocketError`` with status 503 and code ``worker_unavailable``
        (:attr:`ErrorCode.WORKER_UNAVAILABLE`), which isn't retried: call :meth:`deploy` to apply it.
        """
        req = _update(name, min_zoom, max_zoom, layers, attribution, description)
        return cast(Tileset, self._t.send(req))

    def delete(self, name: str) -> None:
        """``DELETE /v1/tilesets/{name}``: stops it and deletes its tiles. Its datasets stay."""
        self._t.send(Request("DELETE", _ts(name)))

    def deploy(self, name: str) -> Tileset:
        """``POST /v1/tilesets/{name}/deploy``: start the tileset's worker again, after a failed start, a
        ``worker_unavailable`` on :meth:`update`, or a pause in the dashboard."""
        return cast(Tileset, self._t.send(Request("POST", f"{_ts(name)}/deploy", unwrap="tileset")))


class AsyncTilesets(AsyncResource):
    """Async version of :class:`Tilesets`."""

    async def list(self) -> List[Tileset]:
        return cast(List[Tileset], await self._t.send(Request("GET", "/tilesets", unwrap="tilesets")) or [])

    async def create(
        self,
        *,
        name: str,
        layers: Sequence[HostedLayerInput],
        min_zoom: Union[int, NotGiven] = NOT_GIVEN,
        max_zoom: Union[int, NotGiven] = NOT_GIVEN,
        attribution: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
    ) -> TilesetCreateResult:
        req = _create(name, layers, min_zoom, max_zoom, attribution, description)
        return _result(await self._t.send(req))

    async def get(self, name: str) -> Tileset:
        return cast(Tileset, await self._t.send(Request("GET", _ts(name), unwrap="tileset")))

    async def update(
        self,
        name: str,
        *,
        min_zoom: Union[int, NotGiven] = NOT_GIVEN,
        max_zoom: Union[int, NotGiven] = NOT_GIVEN,
        layers: Union[Sequence[HostedLayerInput], NotGiven] = NOT_GIVEN,
        attribution: Union[str, NotGiven, None] = NOT_GIVEN,
        description: Union[str, NotGiven, None] = NOT_GIVEN,
    ) -> Tileset:
        req = _update(name, min_zoom, max_zoom, layers, attribution, description)
        return cast(Tileset, await self._t.send(req))

    async def delete(self, name: str) -> None:
        await self._t.send(Request("DELETE", _ts(name)))

    async def deploy(self, name: str) -> Tileset:
        return cast(Tileset, await self._t.send(Request("POST", f"{_ts(name)}/deploy", unwrap="tileset")))
