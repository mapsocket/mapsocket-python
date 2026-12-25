"""Georeferenced maps: uploads (multipart, sources, size cap, retries), edits, publishing and waiting, and the binary
preview and GeoTIFF downloads."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Dict, Iterator, List

import httpx
import pytest
import respx

from mapsocket import AsyncMapSocket, ErrorCode, MapSocket, MapSocketError
from mapsocket.resources import georef as georef_module

RATE_LIMITED = {"error": {"code": "rate_limited", "message": "Too many requests for this key. Retry in 0s."}}
UNAVAILABLE = {"error": {"code": "unavailable", "message": "Try again"}}
BUSY = {"error": {"code": "busy", "message": "Another image is uploading to this project right now."}}
NOT_PUBLISHED = {"error": {"code": "not_published", "message": "Publish the map first."}}
MAP_ID = "3f2c9a8e-1b7d-4c55-9e0a-6d2f8b1c4a90"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
TIFF = b"II*\x00" + bytes(range(256)) * 8
MAP: Dict[str, Any] = {
    "id": MAP_ID,
    "projectId": "p1",
    "name": "harbour-1890",
    "status": "draft",
    "statusMessage": None,
    "width": 8000,
    "height": 6000,
    "imageUrl": f"https://api.mapsocket.com/v1/georef/maps/{MAP_ID}/image",
    "previewScale": 0.512,
    "gcps": [],
    "transform": "polynomial1",
    "resampling": "bilinear",
    "cropPixels": None,
    "fit": {"transform": "polynomial1", "ok": False, "needed": 3, "residuals": [], "rmse": None},
    "bounds": None,
    "minZoom": None,
    "maxZoom": None,
    "tileJsonUrl": None,
    "tileUrl": None,
    "downloadUrl": None,
    "publishedAt": None,
    "createdAt": "2026-12-25T10:00:00.000Z",
    "updatedAt": "2026-12-25T10:00:00.000Z",
}
READY = {**MAP, "status": "ready", "bounds": [-9.2, 38.6, -9.0, 38.8], "minZoom": 9, "maxZoom": 17}


def body(route: respx.Route, index: int = -1) -> Any:
    return json.loads(route.calls[index].request.content)


def form(route: respx.Route, index: int = -1) -> bytes:
    request = route.calls[index].request
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    content: bytes = request.content
    return content


def test_list_get_update_publish_delete(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/georef/maps").respond(200, json={"maps": [MAP]})
    mock.get(f"/georef/maps/{MAP_ID}").respond(200, json={"map": MAP})
    patched = mock.patch(f"/georef/maps/{MAP_ID}").respond(200, json={"map": MAP})
    published = mock.post(f"/georef/maps/{MAP_ID}/publish").respond(
        202, json={"map": {**MAP, "status": "processing", "statusMessage": "Queued"}}
    )
    deleted = mock.delete(f"/georef/maps/{MAP_ID}").respond(204)

    assert client.georef.list() == [MAP]
    assert client.georef.get(MAP_ID) == MAP
    client.georef.update(
        MAP_ID,
        name="Harbour 1890",
        gcps=[
            {"id": "a", "pixel": (120.5, 340), "lngLat": (-9.14, 38.71)},
            {"id": "b", "pixel": [7800, 300], "lngLat": [-9.01, 38.72], "enabled": False},
        ],
        transform="tps",
        resampling="cubic",
        crop_pixels=[(0, 0), (8000, 0), (8000, 5800)],
    )
    assert body(patched) == {
        "name": "Harbour 1890",
        "gcps": [
            {"id": "a", "pixel": [120.5, 340], "lngLat": [-9.14, 38.71]},
            {"id": "b", "pixel": [7800, 300], "lngLat": [-9.01, 38.72], "enabled": False},
        ],
        "transform": "tps",
        "resampling": "cubic",
        "cropPixels": [[0, 0], [8000, 0], [8000, 5800]],
    }
    client.georef.update(MAP_ID, crop_pixels=None)
    assert body(patched) == {"cropPixels": None}
    assert client.georef.publish(MAP_ID)["status"] == "processing"
    assert published.calls.last.request.content == b""
    client.georef.delete(MAP_ID)
    assert deleted.called


def test_list_tolerates_a_missing_list(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/georef/maps").respond(200, json={})
    assert client.georef.list() == []


def test_upload_sends_a_multipart_form(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/georef/maps").respond(201, json={"map": MAP})
    assert client.georef.upload(PNG, name="Harbour 1890", filename="harbour.png") == MAP
    content = form(route)
    assert b'Content-Disposition: form-data; name="name"\r\n\r\nHarbour 1890\r\n' in content
    assert b'Content-Disposition: form-data; name="file"; filename="harbour.png"' in content
    assert b"Content-Type: application/octet-stream\r\n\r\n" + PNG in content


def test_upload_takes_a_path_or_a_binary_file(
    client: MapSocket, mock: respx.MockRouter, tmp_path: Path
) -> None:
    route = mock.post("/georef/maps").respond(201, json={"map": MAP})
    path = tmp_path / "scan.tif"
    path.write_bytes(TIFF)

    client.georef.upload(path)
    content = form(route)
    assert b'filename="scan.tif"' in content and TIFF in content
    assert b'name="name"' not in content  # the API names it after the file

    client.georef.upload(str(path), filename="other.tif")
    assert b'filename="other.tif"' in form(route)

    with path.open("rb") as f:
        client.georef.upload(f, name="Scan")
    content = form(route)
    assert b'filename="scan.tif"' in content and b"\r\n\r\nScan\r\n" in content and TIFF in content

    client.georef.upload(io.BytesIO(PNG))
    assert b'filename="image"' in form(route)


def test_upload_refuses_text_files_and_other_values(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/georef/maps").respond(201, json={"map": MAP})
    with pytest.raises(MapSocketError) as info:
        client.georef.upload(io.StringIO("not an image"))  # type: ignore[arg-type]
    assert info.value.code == "invalid_request"
    with pytest.raises(MapSocketError):
        client.georef.upload(42)  # type: ignore[arg-type]
    assert not route.called


def test_upload_refuses_images_over_200_mb_before_sending(
    client: MapSocket, mock: respx.MockRouter, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(georef_module, "MAX_UPLOAD_BYTES", 16)
    route = mock.post("/georef/maps").respond(201, json={"map": MAP})
    path = tmp_path / "big.png"
    path.write_bytes(PNG)
    for source in (PNG, path, io.BytesIO(PNG)):
        with pytest.raises(MapSocketError) as info:
            client.georef.upload(source)
        assert (info.value.status, info.value.code) == (0, ErrorCode.PAYLOAD_TOO_LARGE)
    assert not route.called


def test_upload_is_retried_only_after_429_with_the_same_body(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    for status, error in ((503, BUSY), (503, UNAVAILABLE), (502, UNAVAILABLE)):
        mock.reset()
        route = mock.post("/georef/maps").respond(status, json=error)
        with pytest.raises(MapSocketError) as info:
            client.georef.upload(PNG)
        assert info.value.status == status and route.call_count == 1
    assert sleeps == []

    mock.post("/georef/maps").mock(side_effect=httpx.ConnectError("reset"))
    with pytest.raises(MapSocketError) as info:
        client.georef.upload(PNG)
    assert info.value.code == "network_error" and sleeps == []

    mock.reset()
    route = mock.post("/georef/maps").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(201, json={"map": MAP}),
        ]
    )
    assert client.georef.upload(PNG, name="x") == MAP
    assert route.call_count == 2 and len(sleeps) == 1
    first, second = route.calls[0].request, route.calls[1].request
    assert PNG in first.content and PNG in second.content
    assert first.content.count(b"\r\n\r\nx\r\n") == second.content.count(b"\r\n\r\nx\r\n") == 1


def test_publish_is_retried_only_after_429(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post(f"/georef/maps/{MAP_ID}/publish").respond(503, json=UNAVAILABLE)
    with pytest.raises(MapSocketError):
        client.georef.publish(MAP_ID)
    assert route.call_count == 1 and sleeps == []


def test_uploads_and_downloads_wait_longer(mock: respx.MockRouter) -> None:
    timeouts: List[Any] = []

    def record(request: httpx.Request) -> httpx.Response:
        timeouts.append(request.extensions["timeout"]["read"])
        if request.method == "POST":
            return httpx.Response(201, json={"map": MAP})
        return httpx.Response(200, content=PNG)

    mock.post("/georef/maps").mock(side_effect=record)
    mock.get(f"/georef/maps/{MAP_ID}/image").mock(side_effect=record)
    mock.get(f"/georef/maps/{MAP_ID}/download").mock(side_effect=record)
    with MapSocket(secret_key="sk_live_example") as c:
        c.georef.upload(PNG)
        c.georef.image(MAP_ID)
        c.georef.download(MAP_ID)
        c.georef.upload(PNG, timeout=5)
        c.georef.download(MAP_ID, timeout=7)
    with MapSocket(secret_key="sk_live_example", timeout=900) as c:
        c.georef.upload(PNG)
        c.georef.download(MAP_ID)
    assert timeouts == [600.0, 120.0, 120.0, 5, 7, 900.0, 900.0]


def test_wait_for_publish_polls_until_it_is_not_processing(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    processing = {**MAP, "status": "processing", "statusMessage": "Warping and tiling"}
    route = mock.get(f"/georef/maps/{MAP_ID}").mock(
        side_effect=[
            httpx.Response(200, json={"map": processing}),
            httpx.Response(200, json={"map": processing}),
            httpx.Response(200, json={"map": READY}),
        ]
    )
    assert client.georef.wait_for_publish(processing, interval=0.5) == READY
    assert route.call_count == 3 and sleeps == [0.5, 0.5]

    failed = {**MAP, "status": "failed", "statusMessage": "GDAL couldn't warp it"}
    mock.get(f"/georef/maps/{MAP_ID}").respond(200, json={"map": failed})
    assert client.georef.wait_for_publish(MAP_ID)["statusMessage"] == "GDAL couldn't warp it"


def test_wait_for_publish_gives_up_after_its_timeout(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    mock.get(f"/georef/maps/{MAP_ID}").respond(200, json={"map": {**MAP, "status": "processing"}})
    with pytest.raises(MapSocketError) as info:
        client.georef.wait_for_publish(MAP_ID, interval=2, timeout=5)
    assert info.value.code == "timeout"
    assert sleeps == [2, 2]


def test_image_and_download_return_bytes(client: MapSocket, mock: respx.MockRouter) -> None:
    image = mock.get(f"/georef/maps/{MAP_ID}/image").respond(
        200, content=PNG, headers={"Content-Type": "image/png"}
    )
    tif = mock.get(f"/georef/maps/{MAP_ID}/download").respond(
        200, content=TIFF, headers={"Content-Type": "image/tiff"}
    )
    assert client.georef.image(MAP_ID) == PNG
    assert client.georef.download(MAP_ID) == TIFF
    assert image.calls.last.request.headers["accept"] == "*/*"
    assert tif.calls.last.request.headers["authorization"] == "sk_live_example"


def test_download_writes_to_a_path_or_a_file(
    client: MapSocket, mock: respx.MockRouter, tmp_path: Path
) -> None:
    mock.get(f"/georef/maps/{MAP_ID}/download").respond(200, content=TIFF)
    path = tmp_path / "harbour.tif"
    assert client.georef.download(MAP_ID, path) == len(TIFF)
    assert path.read_bytes() == TIFF
    assert not (tmp_path / "harbour.tif.part").exists()

    out = io.BytesIO()
    assert client.georef.download(MAP_ID, to=out) == len(TIFF)
    assert out.getvalue() == TIFF

    mock.get(f"/georef/maps/{MAP_ID}/image").respond(200, content=PNG)
    assert client.georef.image(MAP_ID, str(tmp_path / "preview.png")) == len(PNG)
    assert (tmp_path / "preview.png").read_bytes() == PNG


def test_download_before_publishing_is_not_published(
    client: MapSocket, mock: respx.MockRouter, tmp_path: Path, sleeps: List[float]
) -> None:
    route = mock.get(f"/georef/maps/{MAP_ID}/download").respond(404, json=NOT_PUBLISHED)
    path = tmp_path / "harbour.tif"
    path.write_bytes(b"old")
    with pytest.raises(MapSocketError) as info:
        client.georef.download(MAP_ID, path)
    assert (info.value.status, info.value.code) == (404, ErrorCode.NOT_PUBLISHED)
    assert path.read_bytes() == b"old"  # untouched
    assert route.call_count == 1 and sleeps == []


def test_downloads_retry_before_the_body_starts(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], tmp_path: Path
) -> None:
    route = mock.get(f"/georef/maps/{MAP_ID}/download").mock(
        side_effect=[
            httpx.Response(503, json=UNAVAILABLE),
            httpx.ConnectError("reset"),
            httpx.Response(200, content=TIFF),
        ]
    )
    path = tmp_path / "harbour.tif"
    assert client.georef.download(MAP_ID, path) == len(TIFF)
    assert path.read_bytes() == TIFF
    assert route.call_count == 3 and len(sleeps) == 2


class _BrokenStream(httpx.SyncByteStream):
    def __iter__(self) -> Iterator[bytes]:
        yield TIFF[:100]
        raise httpx.ReadError("connection lost")


def test_a_body_cut_short_is_raised_not_retried(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], tmp_path: Path
) -> None:
    route = mock.get(f"/georef/maps/{MAP_ID}/download").mock(
        return_value=httpx.Response(200, stream=_BrokenStream())
    )
    path = tmp_path / "harbour.tif"
    with pytest.raises(MapSocketError) as info:
        client.georef.download(MAP_ID, path)
    assert info.value.code == "network_error"
    assert route.call_count == 1 and sleeps == []
    assert not path.exists() and not (tmp_path / "harbour.tif.part").exists()


def test_map_ids_are_escaped_and_dot_segments_refused(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/georef/maps/a%2Fb").respond(
        404, json={"error": {"code": "not_found", "message": "Map"}}
    )
    with pytest.raises(MapSocketError):
        client.georef.get("a/b")
    assert route.calls.last.request.url.raw_path == b"/v1/georef/maps/a%2Fb"
    for bad in (".", ".."):
        with pytest.raises(MapSocketError) as info:
            client.georef.download(bad)
        assert info.value.code == "invalid_request"


@pytest.mark.anyio
async def test_async_georef(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float], tmp_path: Path
) -> None:
    mock.get("/georef/maps").respond(200, json={"maps": [MAP]})
    uploaded = mock.post("/georef/maps").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(201, json={"map": MAP}),
        ]
    )
    patched = mock.patch(f"/georef/maps/{MAP_ID}").respond(200, json={"map": MAP})
    mock.post(f"/georef/maps/{MAP_ID}/publish").respond(202, json={"map": {**MAP, "status": "processing"}})
    mock.get(f"/georef/maps/{MAP_ID}").mock(
        side_effect=[
            httpx.Response(200, json={"map": {**MAP, "status": "processing"}}),
            httpx.Response(200, json={"map": READY}),
        ]
    )
    mock.get(f"/georef/maps/{MAP_ID}/image").respond(200, content=PNG)
    mock.get(f"/georef/maps/{MAP_ID}/download").respond(200, content=TIFF)
    mock.delete(f"/georef/maps/{MAP_ID}").respond(204)

    assert await aclient.georef.list() == [MAP]
    assert await aclient.georef.upload(PNG, filename="a.png") == MAP
    assert uploaded.call_count == 2 and len(sleeps) == 1
    await aclient.georef.update(MAP_ID, transform="polynomial2", crop_pixels=None)
    assert body(patched) == {"transform": "polynomial2", "cropPixels": None}
    published = await aclient.georef.publish(MAP_ID)
    assert (await aclient.georef.wait_for_publish(published, interval=1))["status"] == "ready"
    assert await aclient.georef.image(MAP_ID) == PNG
    out = io.BytesIO()
    assert await aclient.georef.image(MAP_ID, out) == len(PNG) and out.getvalue() == PNG
    path = tmp_path / "harbour.tif"
    assert await aclient.georef.download(MAP_ID, path) == len(TIFF)
    assert path.read_bytes() == TIFF
    assert await aclient.georef.download(MAP_ID) == TIFF
    await aclient.georef.delete(MAP_ID)


@pytest.mark.anyio
async def test_async_upload_and_publish_are_not_retried_after_503(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    upload = mock.post("/georef/maps").respond(503, json=BUSY)
    publish = mock.post(f"/georef/maps/{MAP_ID}/publish").respond(503, json=UNAVAILABLE)
    not_published = mock.get(f"/georef/maps/{MAP_ID}/download").respond(404, json=NOT_PUBLISHED)
    with pytest.raises(MapSocketError) as info:
        await aclient.georef.upload(PNG)
    assert info.value.code == ErrorCode.BUSY
    with pytest.raises(MapSocketError):
        await aclient.georef.publish(MAP_ID)
    with pytest.raises(MapSocketError) as info:
        await aclient.georef.download(MAP_ID)
    assert info.value.code == "not_published"
    assert upload.call_count == publish.call_count == not_published.call_count == 1 and sleeps == []
