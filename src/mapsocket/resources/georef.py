from __future__ import annotations

import os
import time
from typing import (
    IO,
    Any,
    Awaitable,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
    cast,
    overload,
)

import httpx

from .._core import NOT_GIVEN, NotGiven, Request, compact, path_segment
from .._errors import MapSocketError
from ..types import GeorefGcp, GeorefMap, GeorefResampling, GeorefTransform
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncGeoref", "Destination", "Georef", "ImageFile"]

MAX_UPLOAD_BYTES = 200 * 1024 * 1024
"""The largest image the API takes (413 ``payload_too_large`` above it)."""

UPLOAD_TIMEOUT = 900.0
"""Uploads wait at least this long per attempt (or the client's timeout, if it's longer): the API waits up to a minute
for the project's previous upload, gives the image 10 minutes to arrive, then reads it. An upload isn't retried after
a timeout, and one that times out on the client may still make a map: check ``list()`` before uploading again."""

DOWNLOAD_TIMEOUT = 120.0
"""Image and GeoTIFF downloads wait at least this long per attempt (or the client's timeout, if it's longer)."""

ImageFile = Union[str, "os.PathLike[str]", bytes, bytearray, memoryview, IO[bytes]]
"""A path to the image, its bytes, or a file opened in binary mode."""

Destination = Union[str, "os.PathLike[str]", IO[bytes]]
"""Where a download goes: a path (written once the whole body has arrived) or a file opened for binary writing."""

_CHUNK = 1 << 20


def _map(map_id: str) -> str:
    return f"/georef/maps/{path_segment(map_id)}"


def _map_id(value: Union[str, Mapping[str, Any]]) -> str:
    return str(value["id"]) if isinstance(value, Mapping) else value


def _too_large(size: int) -> MapSocketError:
    return MapSocketError(
        0,
        "payload_too_large",
        f"The image is {size} bytes; the georeferencer takes images up to 200 MB ({MAX_UPLOAD_BYTES} bytes)",
    )


def _read_image(file: ImageFile, filename: Optional[str]) -> Tuple[bytes, str]:
    """The image's bytes (at most 200 MB) and a file name for the form: ``filename``, else the path's or open file's
    own name, else ``image``."""
    name = filename
    if isinstance(file, (str, os.PathLike)):
        path = os.fspath(file)
        size = os.path.getsize(path)
        if size > MAX_UPLOAD_BYTES:
            raise _too_large(size)
        with open(path, "rb") as f:
            data = f.read()
        name = name or os.path.basename(path)
    elif isinstance(file, (bytes, bytearray, memoryview)):
        data = bytes(file)
    elif hasattr(file, "read"):
        chunks: List[bytes] = []
        total = 0
        while True:
            chunk = file.read(_CHUNK)
            if not chunk:
                break
            if isinstance(chunk, str):
                raise MapSocketError(0, "invalid_request", "Open the image in binary mode ('rb')")
            total += len(chunk)
            if total > MAX_UPLOAD_BYTES:
                raise _too_large(total)
            chunks.append(bytes(chunk))
        data = b"".join(chunks)
        own = getattr(file, "name", None)
        if not name and isinstance(own, str):
            name = os.path.basename(own)
    else:
        raise MapSocketError(
            0, "invalid_request", "file must be a path, bytes or a file opened in binary mode"
        )
    if len(data) > MAX_UPLOAD_BYTES:
        raise _too_large(len(data))
    return data, name or "image"


def _upload(data: bytes, filename: str, name: Optional[str], timeout: float) -> Request:
    # Each upload makes a new map: retried only after 429 rate_limited, which the API sends before reading it.
    return Request(
        "POST",
        "/georef/maps",
        files={"file": (filename, data, "application/octet-stream")},
        data={"name": name} if name is not None else None,
        unwrap="map",
        retry_unsafe=True,
        timeout=timeout,
    )


def _gcp(point: GeorefGcp) -> Dict[str, Any]:
    item: Dict[str, Any] = dict(point)
    item["pixel"] = list(point["pixel"])
    item["lngLat"] = list(point["lngLat"])
    return item


def _update(
    map_id: str,
    name: Union[str, NotGiven],
    gcps: Union[Sequence[GeorefGcp], NotGiven],
    transform: Union[GeorefTransform, NotGiven],
    resampling: Union[GeorefResampling, NotGiven],
    crop_pixels: Union[Sequence[Sequence[float]], NotGiven, None],
) -> Request:
    body = compact(
        {
            "name": name,
            "gcps": [_gcp(g) for g in gcps] if not isinstance(gcps, NotGiven) else gcps,
            "transform": transform,
            "resampling": resampling,
            "cropPixels": (
                [list(p) for p in crop_pixels]
                if crop_pixels is not None and not isinstance(crop_pixels, NotGiven)
                else crop_pixels
            ),
        }
    )
    return Request("PATCH", _map(map_id), json=body, unwrap="map")


def _publish(map_id: str) -> Request:
    # Publishing twice would answer 400 (already processing) for the job the first attempt queued.
    return Request("POST", f"{_map(map_id)}/publish", unwrap="map", retry_unsafe=True)


def _binary(map_id: str, what: str, timeout: float) -> Request:
    return Request("GET", f"{_map(map_id)}/{what}", accept="*/*", timeout=timeout)


def _wait_timeout(map_id: str, timeout: float) -> MapSocketError:
    return MapSocketError(0, "timeout", f"Map {map_id} was still processing after {timeout:g} s")


def _part_path(path: str) -> str:
    return f"{path}.part"


def _sync_sink(to: Optional[Destination]) -> Callable[[httpx.Response], Union[bytes, int]]:
    if to is None:
        return lambda response: response.read()
    if isinstance(to, (str, os.PathLike)):
        path = os.fspath(to)

        def to_path(response: httpx.Response) -> int:
            part, written = _part_path(path), 0
            try:
                with open(part, "wb") as f:
                    for chunk in response.iter_bytes():
                        f.write(chunk)
                        written += len(chunk)
                os.replace(part, path)
            except BaseException:
                if os.path.exists(part):
                    os.remove(part)
                raise
            return written

        return to_path
    out = to

    def to_file(response: httpx.Response) -> int:
        written = 0
        for chunk in response.iter_bytes():
            out.write(chunk)
            written += len(chunk)
        return written

    return to_file


def _async_sink(to: Optional[Destination]) -> Callable[[httpx.Response], Awaitable[Union[bytes, int]]]:
    if to is None:

        async def read(response: httpx.Response) -> Union[bytes, int]:
            return await response.aread()

        return read
    if isinstance(to, (str, os.PathLike)):
        path = os.fspath(to)

        async def to_path(response: httpx.Response) -> Union[bytes, int]:
            part, written = _part_path(path), 0
            try:
                with open(part, "wb") as f:
                    async for chunk in response.aiter_bytes():
                        f.write(chunk)
                        written += len(chunk)
                os.replace(part, path)
            except BaseException:
                if os.path.exists(part):
                    os.remove(part)
                raise
            return written

        return to_path
    out = to

    async def to_file(response: httpx.Response) -> Union[bytes, int]:
        written = 0
        async for chunk in response.aiter_bytes():
            out.write(chunk)
            written += len(chunk)
        return written

    return to_file


class Georef(SyncResource):
    """Georeferenced image maps (secret key): upload a scanned map, site plan or aerial photo, match points on it to
    coordinates, and publish it as raster tiles and a Cloud-Optimized GeoTIFF. Only the key's project's maps: any
    other id is 404."""

    def _long(self, timeout: Optional[float], floor: float) -> float:
        return timeout if timeout is not None else max(self._t.config.timeout, floor)

    def list(self) -> List[GeorefMap]:
        """``GET /v1/georef/maps``, most recently changed first."""
        return cast(List[GeorefMap], self._t.send(Request("GET", "/georef/maps", unwrap="maps")) or [])

    def upload(
        self,
        file: ImageFile,
        *,
        name: Optional[str] = None,
        filename: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> GeorefMap:
        """``POST /v1/georef/maps``: upload an image as multipart/form-data (``file`` and ``name``).

        ``file`` is a path, the image's bytes, or a file opened in binary mode: PNG, JPEG, TIFF, WebP, JPEG 2000, GIF
        or BMP, told apart by its contents. It's read into memory first (so a 429 ``rate_limited`` can be retried
        with the same body), up to 200 MB: a larger one raises ``payload_too_large`` before anything is sent.
        ``name`` (at most 120 characters) defaults to the file name without its extension; ``filename`` defaults to
        the path's or open file's name, else ``image``. ``timeout`` is per attempt, default the client's timeout or
        15 minutes, whichever is longer.

        Retried only after 429 ``rate_limited``: each upload makes a new map. Errors: 402 ``plan_limit`` over the
        plan's maps, 400 for anything that isn't one of those images, 503 ``busy`` while another upload to the
        project is arriving.
        """
        data, fname = _read_image(file, filename)
        return cast(GeorefMap, self._t.send(_upload(data, fname, name, self._long(timeout, UPLOAD_TIMEOUT))))

    def get(self, map_id: str) -> GeorefMap:
        """``GET /v1/georef/maps/{id}``: poll this for ``status`` after :meth:`publish`, or use
        :meth:`wait_for_publish`."""
        return cast(GeorefMap, self._t.send(Request("GET", _map(map_id), unwrap="map")))

    def update(
        self,
        map_id: str,
        *,
        name: Union[str, NotGiven] = NOT_GIVEN,
        gcps: Union[Sequence[GeorefGcp], NotGiven] = NOT_GIVEN,
        transform: Union[GeorefTransform, NotGiven] = NOT_GIVEN,
        resampling: Union[GeorefResampling, NotGiven] = NOT_GIVEN,
        crop_pixels: Union[Sequence[Sequence[float]], NotGiven, None] = NOT_GIVEN,
    ) -> GeorefMap:
        """``PATCH /v1/georef/maps/{id}``: what you leave out stays as it is.

        ``gcps`` replaces the whole list (up to 500): ``{"id": "a", "pixel": [x, y], "lngLat": [lng, lat],
        "enabled": True}``, pixels in the full-resolution image with the origin at its top-left. ``transform``:
        ``polynomial1`` (affine, 3+ points), ``polynomial2`` (6+) or ``tps`` (thin-plate spline, 3+). ``resampling``:
        ``near``, ``bilinear`` (default), ``cubic`` or ``lanczos``. ``crop_pixels``: a polygon in image pixels (3-200
        ``[x, y]`` points) that hides the margin; ``None`` clears it. The response's ``fit`` has each point's error
        in meters. Nothing published changes until you publish again.
        """
        req = _update(map_id, name, gcps, transform, resampling, crop_pixels)
        return cast(GeorefMap, self._t.send(req))

    def publish(self, map_id: str) -> GeorefMap:
        """``POST /v1/georef/maps/{id}/publish``: queue the map for warping and tiling (202, ``status:
        "processing"``). Publishes what was saved when it's called. 400 with too few enabled points for the transform,
        or while it's already processing. Retried only after 429 ``rate_limited``."""
        return cast(GeorefMap, self._t.send(_publish(map_id)))

    def wait_for_publish(
        self,
        map_id: Union[str, Mapping[str, Any]],
        *,
        interval: float = 2.0,
        timeout: float = 600.0,
    ) -> GeorefMap:
        """Poll :meth:`get` every ``interval`` seconds until the map is no longer ``processing``, and return it:
        ``ready`` (with ``bounds``, zooms and URLs) or ``failed`` (``statusMessage`` says why). Takes a map id or a
        map. Raises ``MapSocketError`` code ``timeout`` after ``timeout`` seconds."""
        mid = _map_id(map_id)
        started, waited = time.monotonic(), 0.0
        while True:
            current = self.get(mid)
            if current.get("status") != "processing":
                return current
            if max(waited, time.monotonic() - started) + interval > timeout:
                raise _wait_timeout(mid, timeout)
            self._t.sleep(interval)
            waited += interval

    def delete(self, map_id: str) -> None:
        """``DELETE /v1/georef/maps/{id}``: the map, its image, GeoTIFF and tiles."""
        self._t.send(Request("DELETE", _map(map_id)))

    @overload
    def image(self, map_id: str, to: None = None, *, timeout: Optional[float] = None) -> bytes: ...

    @overload
    def image(self, map_id: str, to: Destination, *, timeout: Optional[float] = None) -> int: ...

    def image(
        self, map_id: str, to: Optional[Destination] = None, *, timeout: Optional[float] = None
    ) -> Union[bytes, int]:
        """``GET /v1/georef/maps/{id}/image``: the preview image (PNG or JPEG, at most 4096 px on the long side) to
        place points on. Divide its pixel coordinates by ``previewScale`` for ``gcps``.

        Returns the bytes; with ``to`` (a path or a binary file) it's written there as it arrives and the number of
        bytes is returned instead. A path is written as ``<path>.part`` and renamed when complete.
        """
        req = _binary(map_id, "image", self._long(timeout, DOWNLOAD_TIMEOUT))
        return self._t.stream(req, _sync_sink(to))

    @overload
    def download(self, map_id: str, to: None = None, *, timeout: Optional[float] = None) -> bytes: ...

    @overload
    def download(self, map_id: str, to: Destination, *, timeout: Optional[float] = None) -> int: ...

    def download(
        self, map_id: str, to: Optional[Destination] = None, *, timeout: Optional[float] = None
    ) -> Union[bytes, int]:
        """``GET /v1/georef/maps/{id}/download``: the warped Cloud-Optimized GeoTIFF (EPSG:3857). 404
        ``not_published`` until the map has been published once.

        Returns the bytes; with ``to`` (a path or a binary file) it's written there as it arrives and the number of
        bytes is returned instead, which suits large maps. ``timeout`` is per attempt (each read, for httpx), default
        the client's timeout or 2 minutes, whichever is longer.
        """
        req = _binary(map_id, "download", self._long(timeout, DOWNLOAD_TIMEOUT))
        return self._t.stream(req, _sync_sink(to))


class AsyncGeoref(AsyncResource):
    """Async version of :class:`Georef`."""

    def _long(self, timeout: Optional[float], floor: float) -> float:
        return timeout if timeout is not None else max(self._t.config.timeout, floor)

    async def list(self) -> List[GeorefMap]:
        return cast(List[GeorefMap], await self._t.send(Request("GET", "/georef/maps", unwrap="maps")) or [])

    async def upload(
        self,
        file: ImageFile,
        *,
        name: Optional[str] = None,
        filename: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> GeorefMap:
        """See :meth:`Georef.upload`. A path or open file is read before the upload starts."""
        data, fname = _read_image(file, filename)
        req = _upload(data, fname, name, self._long(timeout, UPLOAD_TIMEOUT))
        return cast(GeorefMap, await self._t.send(req))

    async def get(self, map_id: str) -> GeorefMap:
        return cast(GeorefMap, await self._t.send(Request("GET", _map(map_id), unwrap="map")))

    async def update(
        self,
        map_id: str,
        *,
        name: Union[str, NotGiven] = NOT_GIVEN,
        gcps: Union[Sequence[GeorefGcp], NotGiven] = NOT_GIVEN,
        transform: Union[GeorefTransform, NotGiven] = NOT_GIVEN,
        resampling: Union[GeorefResampling, NotGiven] = NOT_GIVEN,
        crop_pixels: Union[Sequence[Sequence[float]], NotGiven, None] = NOT_GIVEN,
    ) -> GeorefMap:
        req = _update(map_id, name, gcps, transform, resampling, crop_pixels)
        return cast(GeorefMap, await self._t.send(req))

    async def publish(self, map_id: str) -> GeorefMap:
        return cast(GeorefMap, await self._t.send(_publish(map_id)))

    async def wait_for_publish(
        self,
        map_id: Union[str, Mapping[str, Any]],
        *,
        interval: float = 2.0,
        timeout: float = 600.0,
    ) -> GeorefMap:
        mid = _map_id(map_id)
        started, waited = time.monotonic(), 0.0
        while True:
            current = await self.get(mid)
            if current.get("status") != "processing":
                return current
            if max(waited, time.monotonic() - started) + interval > timeout:
                raise _wait_timeout(mid, timeout)
            await self._t.sleep(interval)
            waited += interval

    async def delete(self, map_id: str) -> None:
        await self._t.send(Request("DELETE", _map(map_id)))

    @overload
    async def image(self, map_id: str, to: None = None, *, timeout: Optional[float] = None) -> bytes: ...

    @overload
    async def image(self, map_id: str, to: Destination, *, timeout: Optional[float] = None) -> int: ...

    async def image(
        self, map_id: str, to: Optional[Destination] = None, *, timeout: Optional[float] = None
    ) -> Union[bytes, int]:
        req = _binary(map_id, "image", self._long(timeout, DOWNLOAD_TIMEOUT))
        return await self._t.stream(req, _async_sink(to))

    @overload
    async def download(self, map_id: str, to: None = None, *, timeout: Optional[float] = None) -> bytes: ...

    @overload
    async def download(self, map_id: str, to: Destination, *, timeout: Optional[float] = None) -> int: ...

    async def download(
        self, map_id: str, to: Optional[Destination] = None, *, timeout: Optional[float] = None
    ) -> Union[bytes, int]:
        req = _binary(map_id, "download", self._long(timeout, DOWNLOAD_TIMEOUT))
        return await self._t.stream(req, _async_sink(to))
