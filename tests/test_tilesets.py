"""Tilesets: every call, bodies, path escaping, the 503 worker_unavailable answer and retries."""

from __future__ import annotations

import json
from typing import Any, List

import httpx
import pytest
import respx

from mapsocket import AsyncMapSocket, ErrorCode, MapSocket, MapSocketError
from mapsocket.types import Tileset

RATE_LIMITED = {"error": {"code": "rate_limited", "message": "Too many requests for this key. Retry in 0s."}}
UNAVAILABLE = {"error": {"code": "unavailable", "message": "Try again"}}
NOT_APPLIED = {
    "error": {
        "code": "worker_unavailable",
        "message": "Saved, but the worker couldn't take the change yet (down). Deploy the tileset again.",
    }
}
TILESET = {
    "id": "s1",
    "name": "stores-live",
    "minZoom": 0,
    "maxZoom": 14,
    "layers": [
        {
            "dataset": "stores",
            "properties": ["status"],
            "allProperties": False,
            "minZoom": None,
            "maxZoom": None,
            "simplifyTolerance": None,
            "derivedPoints": ["centroid"],
        }
    ],
    "layerNames": ["stores", "stores_centroids"],
    "attribution": None,
    "description": None,
    "status": "live",
    "statusMessage": None,
    "tileJsonUrl": "https://tiles.mapsocket.com/t/acme/web/stores-live.json",
    "tileUrl": "https://tiles.mapsocket.com/t/acme/web/stores-live/{z}/{x}/{y}.pbf",
    "eventsUrl": "https://tiles.mapsocket.com/t/acme/web/stores-live/events",
    "tilesStatus": "live",
    "tilesStatusReason": None,
    "tilesQuarantinedUntil": None,
    "lastUpdateAt": None,
    "createdAt": "2026-12-25T10:00:00.000Z",
}


def body(route: respx.Route, index: int = -1) -> Any:
    return json.loads(route.calls[index].request.content)


def test_list_create_get_update_delete_deploy(client: MapSocket, mock: respx.MockRouter) -> None:
    listed = mock.get("/tilesets").respond(200, json={"tilesets": [TILESET]})
    created = mock.post("/tilesets").respond(201, json={"tileset": TILESET})
    got = mock.get("/tilesets/stores-live").respond(200, json={"tileset": TILESET})
    patched = mock.patch("/tilesets/stores-live").respond(200, json={"tileset": {**TILESET, "maxZoom": 16}})
    deleted = mock.delete("/tilesets/stores-live").respond(204)
    deployed = mock.post("/tilesets/stores-live/deploy").respond(200, json={"tileset": TILESET})

    assert client.tilesets.list() == [TILESET]
    result = client.tilesets.create(
        name="stores-live",
        layers=[{"dataset": "stores", "properties": ("status",), "derivedPoints": ("centroid",)}],
        max_zoom=14,
        attribution="© Acme",
    )
    assert result == {"tileset": TILESET}
    assert "deployError" not in result
    assert body(created) == {
        "name": "stores-live",
        "maxZoom": 14,
        "layers": [{"dataset": "stores", "properties": ["status"], "derivedPoints": ["centroid"]}],
        "attribution": "© Acme",
    }
    assert client.tilesets.get("stores-live")["layerNames"] == ["stores", "stores_centroids"]
    assert client.tilesets.update("stores-live", max_zoom=16, attribution=None)["maxZoom"] == 16
    assert body(patched) == {"maxZoom": 16, "attribution": None}
    client.tilesets.delete("stores-live")
    assert client.tilesets.deploy("stores-live") == TILESET
    assert listed.called and got.called and deleted.called and deployed.called


def test_update_sends_an_empty_property_list_and_replaces_layers(
    client: MapSocket, mock: respx.MockRouter
) -> None:
    patched = mock.patch("/tilesets/t").respond(200, json={"tileset": TILESET})
    client.tilesets.update("t", layers=[{"dataset": "stores", "properties": []}], description=None)
    assert body(patched) == {"layers": [{"dataset": "stores", "properties": []}], "description": None}


def test_create_returns_the_deploy_error(client: MapSocket, mock: respx.MockRouter) -> None:
    failed = {**TILESET, "status": "failed", "statusMessage": "No worker"}
    error = {
        "code": "worker_unavailable",
        "message": "Made, but its worker couldn't start yet. Deploy it again.",
    }
    mock.post("/tilesets").respond(201, json={"tileset": failed, "deployError": error})
    result = client.tilesets.create(name="stores-live", layers=[{"dataset": "stores"}])
    assert result["tileset"]["status"] == "failed"
    assert result["deployError"]["code"] == ErrorCode.WORKER_UNAVAILABLE


def test_list_tolerates_a_missing_list(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/tilesets").respond(200, json={})
    assert client.tilesets.list() == []


def test_names_are_escaped_and_dot_segments_refused(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/tilesets/a%2Fb").respond(200, json={"tileset": TILESET})
    client.tilesets.get("a/b")
    assert route.calls.last.request.url.raw_path == b"/v1/tilesets/a%2Fb"
    for bad in (".", ".."):
        with pytest.raises(MapSocketError) as info:
            client.tilesets.deploy(bad)
        assert info.value.code == "invalid_request"


def test_update_raises_worker_unavailable_without_retrying(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.patch("/tilesets/stores-live").respond(503, json=NOT_APPLIED)
    with pytest.raises(MapSocketError) as info:
        client.tilesets.update("stores-live", layers=[{"dataset": "stores"}, {"dataset": "roads"}])
    assert info.value.status == 503
    assert info.value.code == ErrorCode.WORKER_UNAVAILABLE
    assert "Saved" in info.value.message
    assert route.call_count == 1 and sleeps == []


def test_create_is_retried_only_after_429_rate_limited(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    down = mock.post("/tilesets").respond(503, json=UNAVAILABLE)
    with pytest.raises(MapSocketError) as info:
        client.tilesets.create(name="t", layers=[{"dataset": "stores"}])
    assert info.value.status == 503 and down.call_count == 1 and sleeps == []

    mock.post("/tilesets").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(201, json={"tileset": TILESET}),
        ]
    )
    assert client.tilesets.create(name="t", layers=[{"dataset": "stores"}])["tileset"] == TILESET
    assert len(sleeps) == 1


def test_deploy_and_reads_keep_the_usual_retries(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/tilesets/t/deploy").mock(
        side_effect=[httpx.Response(503, json=UNAVAILABLE), httpx.Response(200, json={"tileset": TILESET})]
    )
    assert client.tilesets.deploy("t") == TILESET
    assert route.call_count == 2 and len(sleeps) == 1


def test_plan_limit_and_dashboard_only(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.post("/tilesets").respond(
        402, json={"error": {"code": "plan_limit", "message": "Your plan has 1 tileset."}}
    )
    mock.get("/tilesets/parcels").respond(
        400, json={"error": {"code": "dashboard_only", "message": "parcels reads your own database."}}
    )
    with pytest.raises(MapSocketError) as info:
        client.tilesets.create(name="t", layers=[{"dataset": "stores"}])
    assert (info.value.status, info.value.code) == (402, "plan_limit")
    with pytest.raises(MapSocketError) as info:
        client.tilesets.get("parcels")
    assert info.value.code == ErrorCode.DASHBOARD_ONLY


@pytest.mark.anyio
async def test_async_tilesets(aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    mock.get("/tilesets").respond(200, json={"tilesets": [TILESET]})
    created = mock.post("/tilesets").respond(201, json={"tileset": TILESET})
    mock.get("/tilesets/t").respond(200, json={"tileset": TILESET})
    mock.delete("/tilesets/t").respond(204)
    mock.post("/tilesets/t/deploy").respond(200, json={"tileset": TILESET})
    not_applied = mock.patch("/tilesets/t").respond(503, json=NOT_APPLIED)

    assert await aclient.tilesets.list() == [TILESET]
    assert (await aclient.tilesets.create(name="t", layers=[{"dataset": "stores"}], min_zoom=2))[
        "tileset"
    ] == TILESET
    assert body(created) == {"name": "t", "minZoom": 2, "layers": [{"dataset": "stores"}]}
    assert await aclient.tilesets.get("t") == TILESET
    with pytest.raises(MapSocketError) as info:
        await aclient.tilesets.update("t", max_zoom=12)
    assert info.value.code == "worker_unavailable" and not_applied.call_count == 1 and sleeps == []
    assert await aclient.tilesets.deploy("t") == TILESET
    await aclient.tilesets.delete("t")


def test_a_quarantined_tileset_says_why_and_until_when(client: MapSocket, mock: respx.MockRouter) -> None:
    quarantined: Tileset = {
        "id": "s1",
        "name": "stores-live",
        "status": "live",
        "tilesStatus": "quarantined",
        "tilesStatusReason": "The tile server crashed repeatedly while serving this tileset's tiles.",
        "tilesQuarantinedUntil": "2026-12-27T12:00:00.000Z",
    }
    mock.get("/tilesets/stores-live").respond(200, json={"tileset": quarantined})
    tileset = client.tilesets.get("stores-live")
    assert tileset["tilesStatus"] == "quarantined"
    assert tileset["tilesQuarantinedUntil"] == "2026-12-27T12:00:00.000Z"
    assert tileset["tilesStatusReason"]


BUILD = {
    "id": "b1",
    "reason": "manual",
    "status": "queued",
    "attempt": 0,
    "step": None,
    "rows": None,
    "tiles": None,
    "bytes": None,
    "error": None,
    "requestedAt": "2026-12-30T10:00:00.000Z",
    "startedAt": None,
    "finishedAt": None,
}


def test_pre_built_tiles_on_build_list_and_cancel(client: MapSocket, mock: respx.MockRouter) -> None:
    built = {**TILESET, "tilesMode": "built", "build": {**BUILD, "reason": "first"}, "builtAt": None}
    patched = mock.patch("/tilesets/stores-live").respond(200, json={"tileset": built})
    queued = mock.post("/tilesets/stores-live/build").respond(202, json={"build": BUILD})
    mock.get("/tilesets/stores-live/builds").respond(200, json={"builds": [BUILD]})
    canceled = mock.delete("/tilesets/stores-live/builds/b%2F1").respond(
        200, json={"build": {**BUILD, "status": "canceled"}}
    )

    assert client.tilesets.update("stores-live", tiles="built")["tilesMode"] == "built"
    assert body(patched) == {"tiles": "built"}
    assert client.tilesets.build("stores-live") == BUILD
    assert queued.call_count == 1
    assert client.tilesets.list_builds("stores-live") == [BUILD]
    assert client.tilesets.cancel_build("stores-live", "b/1")["status"] == "canceled"
    assert canceled.calls.last.request.url.raw_path == b"/v1/tilesets/stores-live/builds/b%2F1"


def test_build_errors_and_retries(client: MapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    mock.get("/tilesets/t/builds").respond(200, json={})
    assert client.tilesets.list_builds("t") == []

    backoff = mock.post("/tilesets/t/build").respond(
        429,
        json={"error": {"code": "build_backoff", "message": "Its last two builds failed."}},
        headers={"Retry-After": "3600"},
    )
    with pytest.raises(MapSocketError) as info:
        client.tilesets.build("t")
    assert (info.value.status, info.value.code) == (429, ErrorCode.BUILD_BACKOFF)
    assert info.value.retry_after == 3600
    assert backoff.call_count == 1 and sleeps == []

    mock.post("/tilesets/off/build").respond(
        400, json={"error": {"code": "not_built", "message": "Pre-built tiles are off."}}
    )
    with pytest.raises(MapSocketError) as info:
        client.tilesets.build("off")
    assert info.value.code == ErrorCode.NOT_BUILT

    # A 503 may come after the build was queued, and that build may end before a retry: not retried.
    down = mock.post("/tilesets/t2/build").respond(503, json=UNAVAILABLE)
    with pytest.raises(MapSocketError) as info:
        client.tilesets.build("t2")
    assert info.value.status == 503 and down.call_count == 1 and sleeps == []

    limited = mock.post("/tilesets/t3/build").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(202, json={"build": BUILD}),
        ]
    )
    assert client.tilesets.build("t3") == BUILD
    assert limited.call_count == 2 and len(sleeps) == 1


@pytest.mark.anyio
async def test_async_builds(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    patched = mock.patch("/tilesets/t").respond(200, json={"tileset": {**TILESET, "tilesMode": "on_demand"}})
    mock.post("/tilesets/t/build").respond(200, json={"build": BUILD})
    mock.get("/tilesets/t/builds").respond(200, json={"builds": [BUILD]})
    mock.delete("/tilesets/t/builds/b1").respond(200, json={"build": BUILD})
    assert (await aclient.tilesets.update("t", tiles="on_demand"))["tilesMode"] == "on_demand"
    assert body(patched) == {"tiles": "on_demand"}
    assert await aclient.tilesets.build("t") == BUILD
    assert await aclient.tilesets.list_builds("t") == [BUILD]
    assert await aclient.tilesets.cancel_build("t", "b1") == BUILD
