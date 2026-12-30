from __future__ import annotations

from typing import Any, Dict, List, Sequence, Union, cast

from .._core import NOT_GIVEN, NotGiven, Request, compact, path_segment
from ..types import HostedLayerInput, TileBuild, Tileset, TilesetCreateResult, TilesMode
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
    tiles: Union[TilesMode, NotGiven],
) -> Request:
    body = compact(
        {
            "minZoom": min_zoom,
            "maxZoom": max_zoom,
            "layers": _layers(layers),
            "attribution": attribution,
            "description": description,
            "tiles": tiles,
        }
    )
    return Request("PATCH", _ts(name), json=body, unwrap="tileset")


def _build(name: str) -> Request:
    # Not safe to send twice: the API answers an open build instead of queuing another, but a first attempt whose
    # build already ended by the retry would be followed by a second build (and a second of the month's).
    return Request("POST", f"{_ts(name)}/build", unwrap="build", retry_unsafe=True)


def _builds(name: str) -> Request:
    return Request("GET", f"{_ts(name)}/builds", unwrap="builds")


def _cancel_build(name: str, build_id: str) -> Request:
    return Request("DELETE", f"{_ts(name)}/builds/{path_segment(build_id)}", unwrap="build")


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
        tiles: Union[TilesMode, NotGiven] = NOT_GIVEN,
    ) -> Tileset:
        """``PATCH /v1/tilesets/{name}``: what you leave out stays; ``None`` clears ``attribution`` or
        ``description``. ``layers`` replaces the whole list.

        ``tiles="built"`` turns pre-built tiles on: MapSocket builds the whole tileset into a file and serves that,
        still following every write; it's served on demand until the first build is in. Within the plan's
        ``tileBuilds`` (402 ``plan_limit`` over it, with nothing in the call saved). ``tiles="on_demand"`` turns them
        off: open builds are canceled and the file dropped.

        New layers reach a running tileset by restarting its worker (with empty tiles). If that can't happen yet the
        change is saved anyway and this raises ``MapSocketError`` with status 503 and code ``worker_unavailable``
        (:attr:`ErrorCode.WORKER_UNAVAILABLE`), which isn't retried: call :meth:`deploy` to apply it.
        """
        req = _update(name, min_zoom, max_zoom, layers, attribution, description, tiles)
        return cast(Tileset, self._t.send(req))

    def delete(self, name: str) -> None:
        """``DELETE /v1/tilesets/{name}``: stops it and deletes its tiles. Its datasets stay."""
        self._t.send(Request("DELETE", _ts(name)))

    def deploy(self, name: str) -> Tileset:
        """``POST /v1/tilesets/{name}/deploy``: start the tileset's worker again, after a failed start, a
        ``worker_unavailable`` on :meth:`update`, or a pause in the dashboard."""
        return cast(Tileset, self._t.send(Request("POST", f"{_ts(name)}/deploy", unwrap="tileset")))

    def build(self, name: str) -> TileBuild:
        """``POST /v1/tilesets/{name}/build``: Build now, for a tileset with pre-built tiles on. Returns the build
        queued, or the open one if there is one. Counts against the plan's ``tileBuildsPerMonth`` once it starts.
        Retried only after 429 ``rate_limited``: after a timeout or 5xx the build may have been queued (see
        :meth:`list_builds`).

        Errors: 400 ``not_built`` (pre-built tiles off), 409 ``not_running`` (paused or failed: :meth:`deploy` it),
        402 ``plan_limit``, 429 ``build_backoff`` after two failed builds in a row of the same definition
        (``retry_after`` says when; never retried)."""
        return cast(TileBuild, self._t.send(_build(name)))

    def list_builds(self, name: str) -> List[TileBuild]:
        """``GET /v1/tilesets/{name}/builds``: its last 20 builds, newest first."""
        return cast(List[TileBuild], self._t.send(_builds(name)) or [])

    def cancel_build(self, name: str, build_id: str) -> TileBuild:
        """``DELETE /v1/tilesets/{name}/builds/{build_id}``: cancel an open build; one that already ended is returned
        as it is."""
        return cast(TileBuild, self._t.send(_cancel_build(name, build_id)))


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
        tiles: Union[TilesMode, NotGiven] = NOT_GIVEN,
    ) -> Tileset:
        req = _update(name, min_zoom, max_zoom, layers, attribution, description, tiles)
        return cast(Tileset, await self._t.send(req))

    async def delete(self, name: str) -> None:
        await self._t.send(Request("DELETE", _ts(name)))

    async def deploy(self, name: str) -> Tileset:
        return cast(Tileset, await self._t.send(Request("POST", f"{_ts(name)}/deploy", unwrap="tileset")))

    async def build(self, name: str) -> TileBuild:
        return cast(TileBuild, await self._t.send(_build(name)))

    async def list_builds(self, name: str) -> List[TileBuild]:
        return cast(List[TileBuild], await self._t.send(_builds(name)) or [])

    async def cancel_build(self, name: str, build_id: str) -> TileBuild:
        return cast(TileBuild, await self._t.send(_cancel_build(name, build_id)))
