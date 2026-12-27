"""Hosted datasets: every call, path escaping and refusals, paging, imports, retries and timeouts."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest
import respx

from mapsocket import AsyncMapSocket, ErrorCode, MapSocket, MapSocketError
from mapsocket.types import Dataset

RATE_LIMITED = {"error": {"code": "rate_limited", "message": "Too many requests for this key. Retry in 0s."}}
UNAVAILABLE = {"error": {"code": "unavailable", "message": "Try again"}}
DATASET = {"id": "d1", "name": "stores", "columns": [{"name": "status", "type": "text"}]}
POINT = {"type": "Point", "coordinates": [2.35, 48.86]}


def feature(fid: Any) -> Dict[str, Any]:
    return {"type": "Feature", "id": fid, "geometry": POINT, "properties": {"status": "open"}}


def body(route: respx.Route, index: int = -1) -> Any:
    return json.loads(route.calls[index].request.content)


def test_list_create_get_update_delete(client: MapSocket, mock: respx.MockRouter) -> None:
    listed = mock.get("/datasets").respond(200, json={"datasets": [DATASET]})
    created = mock.post("/datasets").respond(201, json={"dataset": DATASET})
    got = mock.get("/datasets/stores").respond(200, json={"dataset": DATASET})
    patched = mock.patch("/datasets/stores").respond(200, json={"dataset": {**DATASET, "name": "shops"}})
    deleted = mock.delete("/datasets/stores").respond(204)

    assert client.datasets.list() == [DATASET]
    assert (
        client.datasets.create(
            name="stores", geometry_type="Point", columns=[{"name": "status", "type": "text"}]
        )
        == DATASET
    )
    assert body(created) == {
        "name": "stores",
        "geometryType": "Point",
        "columns": [{"name": "status", "type": "text"}],
    }
    assert client.datasets.get("stores") == DATASET
    assert client.datasets.update("stores", name="shops", description=None)["name"] == "shops"
    assert body(patched) == {"name": "shops", "description": None}
    client.datasets.delete("stores")
    assert listed.called and got.called and deleted.called


def test_list_tolerates_a_missing_list(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/datasets").respond(200, json={})
    mock.get("/datasets/stores/imports").respond(200, json={})
    assert client.datasets.list() == []
    assert client.datasets.list_imports("stores") == []


def test_add_and_drop_columns(client: MapSocket, mock: respx.MockRouter) -> None:
    added = mock.post("/datasets/stores/columns").respond(201, json={"dataset": DATASET})
    dropped = mock.delete("/datasets/stores/columns/rating").respond(200, json={"dataset": DATASET})
    assert client.datasets.add_column("stores", name="rating", type="number") == DATASET
    assert body(added) == {"name": "rating", "type": "number"}
    assert client.datasets.drop_column("stores", "rating") == DATASET
    assert dropped.called


def test_list_features_sends_bbox_limit_and_cursor(client: MapSocket, mock: respx.MockRouter) -> None:
    page = {"type": "FeatureCollection", "features": [feature("a")], "nextCursor": "7"}
    route = mock.get("/datasets/stores/features").respond(200, json=page)
    assert client.datasets.list_features("stores", bbox=(2, 48, 5, 49), limit=1, cursor="3") == page
    assert dict(route.calls.last.request.url.params) == {"bbox": "2,48,5,49", "limit": "1", "cursor": "3"}


def test_iter_features_follows_every_page(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/datasets/stores/features").mock(
        side_effect=[
            httpx.Response(
                200, json={"type": "FeatureCollection", "features": [feature("a")], "nextCursor": "1"}
            ),
            httpx.Response(
                200, json={"type": "FeatureCollection", "features": [feature("b")], "nextCursor": None}
            ),
        ]
    )
    ids = [f["id"] for f in client.datasets.iter_features("stores", bbox=[2, 48, 5, 49], limit=1)]
    assert ids == ["a", "b"]
    assert str(route.calls[0].request.url).endswith("/datasets/stores/features?bbox=2%2C48%2C5%2C49&limit=1")
    assert dict(route.calls[1].request.url.params) == {"bbox": "2,48,5,49", "limit": "1", "cursor": "1"}


def test_iter_features_stops_on_a_repeated_page_and_tolerates_no_features(
    client: MapSocket, mock: respx.MockRouter
) -> None:
    repeat = mock.get("/datasets/stores/features").respond(
        200, json={"type": "FeatureCollection", "features": [feature("a")], "nextCursor": "1"}
    )
    with pytest.raises(MapSocketError) as info:
        list(client.datasets.iter_features("stores"))
    assert info.value.code == "invalid_response"
    assert repeat.call_count == 2

    mock.get("/datasets/empty/features").respond(200, json={"type": "FeatureCollection", "nextCursor": None})
    assert list(client.datasets.iter_features("empty")) == []


def test_put_get_and_delete_one_feature_escaped(client: MapSocket, mock: respx.MockRouter) -> None:
    put = mock.put("/datasets/stores/features/a%2Fb").respond(201, json=feature("a/b"))
    got = mock.get("/datasets/stores/features/17").respond(200, json=feature(17))
    deleted = mock.delete("/datasets/stores/features/17").respond(204)
    assert client.datasets.put_feature(
        "stores", "a/b", geometry=POINT, properties={"status": "open"}
    ) == feature("a/b")
    assert body(put) == {"type": "Feature", "geometry": POINT, "properties": {"status": "open"}}
    assert put.calls.last.request.url.raw_path == b"/v1/datasets/stores/features/a%2Fb"
    assert client.datasets.get_feature("stores", 17)["id"] == 17
    client.datasets.delete_feature("stores", 17)
    assert got.called and deleted.called


def test_put_feature_leaves_out_properties_unless_given(client: MapSocket, mock: respx.MockRouter) -> None:
    put = mock.put("/datasets/stores/features/a").respond(200, json=feature("a"))
    client.datasets.put_feature("stores", "a", geometry=POINT)
    assert body(put) == {"type": "Feature", "geometry": POINT}
    client.datasets.put_feature("stores", "a", geometry=POINT, properties=None)
    assert body(put) == {"type": "Feature", "geometry": POINT, "properties": None}


def test_write_features_adds_type_feature(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/datasets/stores/features").respond(
        200, json={"inserted": 1, "updated": 0, "deleted": 1}
    )
    bare = {"id": "a", "geometry": POINT, "properties": {"status": "open"}}
    result = client.datasets.write_features("stores", upsert=[bare], delete=[9])  # type: ignore[list-item]
    assert result == {"inserted": 1, "updated": 0, "deleted": 1}
    assert body(route) == {"upsert": [feature("a")], "delete": [9]}
    client.datasets.write_features("stores", delete=["x"])
    assert body(route) == {"delete": ["x"]}


@pytest.mark.parametrize("bad", [".", ".."])
def test_refuses_dot_segments(client: MapSocket, mock: respx.MockRouter, bad: str) -> None:
    calls: List[Any] = [
        lambda: client.datasets.get(bad),
        lambda: client.datasets.update(bad, description="x"),
        lambda: client.datasets.delete(bad),
        lambda: client.datasets.add_column(bad, name="a", type="text"),
        lambda: client.datasets.drop_column("stores", bad),
        lambda: client.datasets.list_features(bad),
        lambda: client.datasets.get_feature("stores", bad),
        lambda: client.datasets.put_feature("stores", bad, geometry=POINT),
        lambda: client.datasets.import_file(bad, b"x", filename="a.csv"),
        lambda: client.datasets.get_import("stores", bad),
        lambda: client.datasets.list_imports(bad),
        lambda: client.datasets.export(bad),
    ]
    for call in calls:
        with pytest.raises(MapSocketError) as info:
            call()
        assert info.value.code == "invalid_request"
        assert info.value.status == 0
    assert len(mock.calls) == 0


@pytest.mark.parametrize("bad", [".", ".."])
def test_delete_feature_sends_dot_ids_in_a_batch(client: MapSocket, mock: respx.MockRouter, bad: str) -> None:
    route = mock.post("/datasets/stores/features").respond(
        200, json={"inserted": 0, "updated": 0, "deleted": 1}
    )
    client.datasets.delete_feature("stores", bad)
    assert len(mock.calls) == 1
    assert body(route) == {"delete": [bad]}


def test_import_sends_the_file_as_the_body_with_options_in_the_query(
    client: MapSocket, mock: respx.MockRouter
) -> None:
    queued = {"id": "i1", "dataset": "stores", "status": "queued"}
    route = mock.post("/datasets/stores/import").respond(202, json={"import": queued})
    csv = b"name,lat,lon\nstore-30,43.29,5.36\n"
    result = client.datasets.import_file(
        "stores", csv, filename="shops.csv", mode="upsert", id_property="name", auto_columns=True
    )
    assert result == queued
    request = route.calls.last.request
    assert dict(request.url.params) == {
        "filename": "shops.csv",
        "mode": "upsert",
        "idProperty": "name",
        "autoColumns": "true",
    }
    assert request.headers["content-type"] == "application/octet-stream"
    assert request.content == csv


def test_import_takes_a_path_or_an_open_file(
    client: MapSocket, mock: respx.MockRouter, tmp_path: Path
) -> None:
    route = mock.post("/datasets/stores/import").respond(202, json={"import": {"id": "i1"}})
    path = tmp_path / "parks.geojson"
    path.write_bytes(b'{"type":"FeatureCollection","features":[]}')

    client.datasets.import_file("stores", path)
    assert route.calls.last.request.url.params["filename"] == "parks.geojson"
    assert route.calls.last.request.content == path.read_bytes()

    client.datasets.import_file("stores", str(path), filename="other.json", layer="parks")
    assert dict(route.calls.last.request.url.params) == {"filename": "other.json", "layer": "parks"}

    with path.open("rb") as f:
        client.datasets.import_file("stores", f)
    assert route.calls.last.request.url.params["filename"] == "parks.geojson"

    client.datasets.import_file("stores", io.StringIO("a,b\n1,2\n"), filename="t.csv")
    assert route.calls.last.request.content == b"a,b\n1,2\n"


def test_import_needs_a_filename_for_bytes(client: MapSocket, mock: respx.MockRouter) -> None:
    with pytest.raises(MapSocketError) as info:
        client.datasets.import_file("stores", b"x")
    assert info.value.code == "invalid_request"
    with pytest.raises(MapSocketError):
        client.datasets.import_file("stores", io.BytesIO(b"x"))
    assert len(mock.calls) == 0


def test_get_and_list_imports(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/datasets/stores/imports/i%2F1").respond(200, json={"import": {"id": "i/1", "status": "done"}})
    mock.get("/datasets/stores/imports").respond(200, json={"imports": [{"id": "i1"}]})
    assert client.datasets.get_import("stores", "i/1")["status"] == "done"
    assert client.datasets.list_imports("stores") == [{"id": "i1"}]


def test_wait_for_import_polls_until_it_finishes(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/datasets/stores/imports/i1").mock(
        side_effect=[
            httpx.Response(200, json={"import": {"id": "i1", "status": "queued"}}),
            httpx.Response(200, json={"import": {"id": "i1", "status": "running"}}),
            httpx.Response(200, json={"import": {"id": "i1", "status": "failed", "message": "bad file"}}),
        ]
    )
    done = client.datasets.wait_for_import("stores", {"id": "i1"}, interval=0.5)
    assert done["status"] == "failed" and done["message"] == "bad file"
    assert route.call_count == 3
    assert sleeps == [0.5, 0.5]


def test_wait_for_import_gives_up_after_its_timeout(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/datasets/stores/imports/i1").respond(
        200, json={"import": {"id": "i1", "status": "running"}}
    )
    with pytest.raises(MapSocketError) as info:
        client.datasets.wait_for_import("stores", "i1", interval=2, timeout=5)
    assert info.value.code == "timeout"
    assert route.call_count == 3
    assert sleeps == [2, 2]


def test_export(client: MapSocket, mock: respx.MockRouter) -> None:
    fc = {"type": "FeatureCollection", "features": [feature("a")]}
    mock.get("/datasets/stores/export").respond(200, json=fc)
    assert client.datasets.export("stores") == fc


def test_uploads_and_exports_wait_at_least_two_minutes(mock: respx.MockRouter) -> None:
    export = mock.get("/datasets/stores/export").respond(
        200, json={"type": "FeatureCollection", "features": []}
    )
    upload = mock.post("/datasets/stores/import").respond(202, json={"import": {"id": "i1"}})
    listed = mock.get("/datasets").respond(200, json={"datasets": []})

    def timeouts(route: respx.Route) -> Any:
        return route.calls.last.request.extensions["timeout"]["read"]

    with MapSocket(secret_key="sk_live_example") as c:
        c.datasets.export("stores")
        assert timeouts(export) == 120.0
        c.datasets.import_file("stores", b"x", filename="a.csv")
        assert timeouts(upload) == 120.0
        c.datasets.export("stores", timeout=30)
        assert timeouts(export) == 30
        c.datasets.list()
        assert timeouts(listed) == 10.0
    with MapSocket(secret_key="sk_live_example", timeout=600) as c:
        c.datasets.export("stores")
        assert timeouts(export) == 600.0


def test_creates_and_imports_retry_after_429_rate_limited(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    created = mock.post("/datasets").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(201, json={"dataset": DATASET}),
        ]
    )
    assert client.datasets.create(name="stores") == DATASET
    assert created.call_count == 2

    upload = mock.post("/datasets/stores/import").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(202, json={"import": {"id": "i1"}}),
        ]
    )
    assert client.datasets.import_file("stores", b"abc", filename="a.csv") == {"id": "i1"}
    assert upload.call_count == 2
    assert upload.calls[1].request.content == b"abc"


@pytest.mark.parametrize(
    "call, method, path",
    [
        (lambda c: c.datasets.create(name="stores"), "POST", "/datasets"),
        (
            lambda c: c.datasets.add_column("stores", name="a", type="text"),
            "POST",
            "/datasets/stores/columns",
        ),
        (
            lambda c: c.datasets.import_file("stores", b"x", filename="a.csv"),
            "POST",
            "/datasets/stores/import",
        ),
    ],
    ids=["create", "add_column", "import_file"],
)
def test_unsafe_calls_are_not_retried_after_5xx_or_network_errors(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], call: Any, method: str, path: str
) -> None:
    route = getattr(mock, method.lower())(path).respond(503, json=UNAVAILABLE)
    with pytest.raises(MapSocketError) as info:
        call(client)
    assert info.value.status == 503
    assert route.call_count == 1

    route.side_effect = httpx.ConnectError("boom")
    with pytest.raises(MapSocketError) as info:
        call(client)
    assert info.value.code == "network_error"
    assert route.call_count == 2
    assert sleeps == []


def test_idempotent_calls_keep_the_usual_retries(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/datasets/stores/features").mock(
        side_effect=[
            httpx.Response(503, json=UNAVAILABLE),
            httpx.Response(200, json={"inserted": 1, "updated": 0, "deleted": 0}),
        ]
    )
    client.datasets.write_features("stores", upsert=[{"id": "a", "geometry": POINT}])
    assert route.call_count == 2
    assert len(sleeps) == 1


def test_plan_limits_raise_with_the_api_code(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.post("/datasets/stores/features").respond(
        402,
        json={
            "error": {
                "code": "plan_limit",
                "message": "Your Starter plan includes 50,000 features per project.",
            }
        },
    )
    with pytest.raises(MapSocketError) as info:
        client.datasets.write_features("stores", upsert=[{"id": "a", "geometry": POINT}])
    assert info.value.status == 402
    assert info.value.code == "plan_limit"


# ---------------------------------------------------------------- async


@pytest.mark.anyio
async def test_async_datasets(aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    mock.get("/datasets").respond(200, json={"datasets": [DATASET]})
    created = mock.post("/datasets").respond(201, json={"dataset": DATASET})
    mock.get("/datasets/stores").respond(200, json={"dataset": DATASET})
    mock.patch("/datasets/stores").respond(200, json={"dataset": DATASET})
    mock.delete("/datasets/stores").respond(204)
    mock.post("/datasets/stores/columns").respond(201, json={"dataset": DATASET})
    mock.delete("/datasets/stores/columns/a").respond(200, json={"dataset": DATASET})
    pages = mock.get("/datasets/stores/features").mock(
        side_effect=[
            httpx.Response(200, json={"features": [feature("a")], "nextCursor": "1"}),
            httpx.Response(200, json={"features": [feature("b")], "nextCursor": None}),
        ]
    )
    mock.get("/datasets/stores/features/a%20b").respond(200, json=feature("a b"))
    mock.put("/datasets/stores/features/a").respond(200, json=feature("a"))
    deleted = mock.delete("/datasets/stores/features/a").respond(204)
    batch = mock.post("/datasets/stores/features").respond(
        200, json={"inserted": 0, "updated": 0, "deleted": 1}
    )
    upload = mock.post("/datasets/stores/import").respond(
        202, json={"import": {"id": "i1", "status": "queued"}}
    )
    polls = mock.get("/datasets/stores/imports/i1").mock(
        side_effect=[
            httpx.Response(200, json={"import": {"id": "i1", "status": "running"}}),
            httpx.Response(200, json={"import": {"id": "i1", "status": "done"}}),
            httpx.Response(200, json={"import": {"id": "i1", "status": "done"}}),
        ]
    )
    mock.get("/datasets/stores/imports").respond(200, json={"imports": []})
    mock.get("/datasets/stores/export").respond(200, json={"type": "FeatureCollection", "features": []})

    ds = aclient.datasets
    assert await ds.list() == [DATASET]
    assert await ds.create(name="stores", description="Shops") == DATASET
    assert body(created) == {"name": "stores", "description": "Shops"}
    assert await ds.get("stores") == DATASET
    assert await ds.update("stores", description="x") == DATASET
    await ds.delete("stores")
    assert await ds.add_column("stores", name="a", type="boolean") == DATASET
    assert await ds.drop_column("stores", "a") == DATASET
    assert [f["id"] async for f in ds.iter_features("stores")] == ["a", "b"]
    assert pages.call_count == 2
    assert (await ds.get_feature("stores", "a b"))["id"] == "a b"
    assert (await ds.put_feature("stores", "a", geometry=POINT))["id"] == "a"
    await ds.delete_feature("stores", "a")
    await ds.delete_feature("stores", "..")
    assert deleted.call_count == 1 and body(batch) == {"delete": [".."]}
    queued = await ds.import_file("stores", b"x", filename="a.gpkg", layer="parks")
    assert upload.calls.last.request.url.params["layer"] == "parks"
    assert (await ds.wait_for_import("stores", queued, interval=1))["status"] == "done"
    assert sleeps == [1]
    assert (await ds.get_import("stores", "i1"))["status"] == "done"
    assert polls.call_count == 3
    assert await ds.list_imports("stores") == []
    assert (await ds.export("stores"))["type"] == "FeatureCollection"
    with pytest.raises(MapSocketError) as info:
        await ds.get_feature("stores", ".")
    assert info.value.code == "invalid_request"


@pytest.mark.anyio
async def test_async_create_and_import_are_not_retried_after_503(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    created = mock.post("/datasets").respond(503, json=UNAVAILABLE)
    upload = mock.post("/datasets/stores/import").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(503, json=UNAVAILABLE),
        ]
    )
    with pytest.raises(MapSocketError):
        await aclient.datasets.create(name="stores")
    with pytest.raises(MapSocketError) as info:
        await aclient.datasets.import_file("stores", b"x", filename="a.csv")
    assert info.value.status == 503
    assert created.call_count == 1
    assert upload.call_count == 2
    assert len(sleeps) == 1


# ---------------------------------------------------------------- tiles, feature queries and patches

TILED: Dataset = {
    "id": "d1",
    "name": "stores",
    "columns": [{"name": "status", "type": "text"}],
    "featuresUrl": "https://api.mapsocket.com/v1/datasets/stores/features",
    "tiles": True,
    "tilesStatus": "live",
    "tilesStatusReason": None,
    "tilesQuarantinedUntil": None,
    "tileJsonUrl": "https://tiles.mapsocket.com/t/ana/maps/datasets/stores.json",
    "tileUrl": "https://tiles.mapsocket.com/t/ana/maps/datasets/stores/{z}/{x}/{y}.pbf",
    "eventsUrl": "https://tiles.mapsocket.com/t/ana/maps/datasets/stores/events",
}


def test_create_and_update_send_tiles_only_when_given(client: MapSocket, mock: respx.MockRouter) -> None:
    created = mock.post("/datasets").respond(201, json={"dataset": TILED})
    patched = mock.patch("/datasets/stores").respond(200, json={"dataset": TILED})

    dataset = client.datasets.create(name="stores", tiles=True)
    assert body(created) == {"name": "stores", "tiles": True}
    assert dataset["tiles"] is True and dataset["tilesStatus"] == "live"
    assert dataset["tileJsonUrl"] == TILED["tileJsonUrl"]
    client.datasets.create(name="stores")
    assert body(created) == {"name": "stores"}

    client.datasets.update("stores", tiles=False)
    assert body(patched) == {"tiles": False}
    client.datasets.update("stores", description="Shops")
    assert body(patched) == {"description": "Shops"}


def test_list_features_sends_filters_properties_and_count(client: MapSocket, mock: respx.MockRouter) -> None:
    page: Dict[str, Any] = {"features": [], "nextCursor": None, "count": 3, "countCapped": False}
    route = mock.get("/datasets/stores/features").respond(200, json=page)

    result = client.datasets.list_features(
        "stores",
        bbox=(2, 48, 5, 49),
        filter=["status:eq:open", "opened:gte:2026-01-01T00:00:00Z"],
        properties=["name", "status"],
        limit=0,
        count=True,
    )
    assert result["count"] == 3 and result["countCapped"] is False
    params = route.calls.last.request.url.params
    assert params.get_list("filter") == ["status:eq:open", "opened:gte:2026-01-01T00:00:00Z"]
    assert params["bbox"] == "2,48,5,49"
    assert params["properties"] == "name,status"
    assert params["limit"] == "0"
    assert params["count"] == "true"
    assert "cursor" not in params


def test_list_features_takes_one_filter_and_no_properties(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/datasets/stores/features").respond(200, json={"features": [], "nextCursor": None})

    client.datasets.list_features("stores", filter="name:in:a\\,b,c", properties=[])
    params = route.calls.last.request.url.params
    assert params.get_list("filter") == ["name:in:a\\,b,c"]
    assert params["properties"] == ""
    assert "count" not in params

    client.datasets.list_features("stores", filter=[], properties="name")
    params = route.calls.last.request.url.params
    assert "filter" not in params
    assert params["properties"] == "name"


def test_iter_features_keeps_its_filters_on_every_page(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/datasets/stores/features").mock(
        side_effect=[
            httpx.Response(200, json={"features": [feature("a")], "nextCursor": "1"}),
            httpx.Response(200, json={"features": [feature("b")], "nextCursor": None}),
        ]
    )
    ids = [
        f["id"]
        for f in client.datasets.iter_features(
            "stores", filter=["status:eq:open", "rating:notnull"], properties=["status"]
        )
    ]
    assert ids == ["a", "b"]
    for call in route.calls:
        assert call.request.url.params.get_list("filter") == ["status:eq:open", "rating:notnull"]
        assert call.request.url.params["properties"] == "status"
    assert route.calls[1].request.url.params["cursor"] == "1"


def test_patch_feature_sends_only_what_changes(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.patch("/datasets/stores/features/a%2Fb").respond(200, json=feature("a/b"))

    assert client.datasets.patch_feature("stores", "a/b", properties={"status": None}) == feature("a/b")
    assert body(route) == {"properties": {"status": None}}
    assert route.calls.last.request.url.raw_path == b"/v1/datasets/stores/features/a%2Fb"

    client.datasets.patch_feature("stores", "a/b", geometry=POINT)
    assert body(route) == {"geometry": POINT}
    client.datasets.patch_feature("stores", "a/b", geometry=POINT, properties={"status": "open"})
    assert body(route) == {"geometry": POINT, "properties": {"status": "open"}}


def test_patch_feature_of_a_missing_feature_raises_not_found(
    client: MapSocket, mock: respx.MockRouter
) -> None:
    mock.patch("/datasets/stores/features/nope").respond(
        404, json={"error": {"code": "not_found", "message": "Feature not found"}}
    )
    with pytest.raises(MapSocketError) as info:
        client.datasets.patch_feature("stores", "nope", properties={"status": "open"})
    assert info.value.status == 404 and info.value.code == "not_found"


@pytest.mark.parametrize("bad", [".", ".."])
def test_patch_feature_refuses_dot_ids(client: MapSocket, mock: respx.MockRouter, bad: str) -> None:
    with pytest.raises(MapSocketError) as info:
        client.datasets.patch_feature("stores", bad, properties={"status": "open"})
    assert info.value.code == "invalid_request"
    assert len(mock.calls) == 0


def test_write_features_sends_patches_with_upserts_and_deletes(
    client: MapSocket, mock: respx.MockRouter
) -> None:
    route = mock.post("/datasets/stores/features").respond(
        200, json={"inserted": 1, "updated": 1, "deleted": 1}
    )
    bare = {"id": "a", "geometry": POINT, "properties": {"status": "open"}}
    client.datasets.write_features(
        "stores",
        upsert=[bare],  # type: ignore[list-item]
        patch=[{"id": 7, "properties": {"status": "closed"}}, {"id": "b", "geometry": POINT}],
        delete=["c"],
    )
    assert body(route) == {
        "upsert": [feature("a")],
        "patch": [{"id": 7, "properties": {"status": "closed"}}, {"id": "b", "geometry": POINT}],
        "delete": ["c"],
    }
    client.datasets.write_features("stores", patch=[{"id": "a", "properties": {"status": None}}])
    assert body(route) == {"patch": [{"id": "a", "properties": {"status": None}}]}


def test_export_sends_bbox_filters_and_properties(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/datasets/stores/export").respond(
        200, json={"type": "FeatureCollection", "features": []}
    )

    client.datasets.export("stores", bbox=[2, 48, 5, 49], filter=["status:eq:open"], properties=["status"])
    params = route.calls.last.request.url.params
    assert params["bbox"] == "2,48,5,49"
    assert params.get_list("filter") == ["status:eq:open"]
    assert params["properties"] == "status"

    client.datasets.export("stores")
    assert route.calls.last.request.url.query == b""


def test_feature_query_errors_raise_with_the_api_code(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/datasets/stores/features").respond(
        400,
        json={
            "error": {"code": "invalid_filter", "message": 'filter: "nope" isn\'t a column of this dataset'}
        },
    )
    mock.get("/datasets/stores/export").respond(
        400, json={"error": {"code": "filter_too_broad", "message": "This read took too long"}}
    )
    with pytest.raises(MapSocketError) as info:
        client.datasets.list_features("stores", filter="nope:eq:1")
    assert info.value.status == 400 and info.value.code == ErrorCode.INVALID_FILTER
    with pytest.raises(MapSocketError) as info:
        client.datasets.export("stores", filter="name:contains:a")
    assert info.value.code == ErrorCode.FILTER_TOO_BROAD


def test_reads_busy_is_retried(client: MapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    busy = {"error": {"code": "reads_busy", "message": "Too many filtered reads are running right now."}}
    route = mock.get("/datasets/stores/features").mock(
        side_effect=[
            httpx.Response(503, json=busy, headers={"Retry-After": "1"}),
            httpx.Response(200, json={"features": [], "nextCursor": None, "count": 0, "countCapped": False}),
        ]
    )
    assert client.datasets.list_features("stores", filter="status:eq:open", count=True)["count"] == 0
    assert route.call_count == 2
    assert len(sleeps) == 1 and sleeps[0] >= 1


@pytest.mark.anyio
async def test_async_tiles_queries_and_patches(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    created = mock.post("/datasets").respond(201, json={"dataset": TILED})
    patched = mock.patch("/datasets/stores").respond(200, json={"dataset": {**TILED, "tiles": False}})
    pages = mock.get("/datasets/stores/features").mock(
        side_effect=[
            httpx.Response(200, json={"features": [], "nextCursor": None, "count": 2, "countCapped": False}),
            httpx.Response(200, json={"features": [feature("a")], "nextCursor": "1"}),
            httpx.Response(200, json={"features": [feature("b")], "nextCursor": None}),
        ]
    )
    one = mock.patch("/datasets/stores/features/a").respond(200, json=feature("a"))
    batch = mock.post("/datasets/stores/features").respond(
        200, json={"inserted": 0, "updated": 1, "deleted": 0}
    )
    export = mock.get("/datasets/stores/export").respond(
        200, json={"type": "FeatureCollection", "features": []}
    )

    ds = aclient.datasets
    assert (await ds.create(name="stores", tiles=True))["tilesStatus"] == "live"
    assert body(created) == {"name": "stores", "tiles": True}
    assert (await ds.update("stores", tiles=False))["tiles"] is False
    assert body(patched) == {"tiles": False}
    page = await ds.list_features("stores", filter=["status:eq:open"], properties=[], limit=0, count=True)
    assert page["count"] == 2
    assert pages.calls.last.request.url.params.get_list("filter") == ["status:eq:open"]
    assert pages.calls.last.request.url.params["properties"] == ""
    assert [f["id"] async for f in ds.iter_features("stores", filter="status:eq:open")] == ["a", "b"]
    assert pages.calls.last.request.url.params.get_list("filter") == ["status:eq:open"]
    assert (await ds.patch_feature("stores", "a", properties={"status": "closed"}))["id"] == "a"
    assert body(one) == {"properties": {"status": "closed"}}
    assert (await ds.write_features("stores", patch=[{"id": "a", "geometry": POINT}]))["updated"] == 1
    assert body(batch) == {"patch": [{"id": "a", "geometry": POINT}]}
    await ds.export("stores", bbox=(2, 48, 5, 49), filter="status:eq:open", properties=["status"])
    assert dict(export.calls.last.request.url.params) == {
        "bbox": "2,48,5,49",
        "filter": "status:eq:open",
        "properties": "status",
    }
