from __future__ import annotations

import os
import time
from typing import (
    IO,
    Any,
    AsyncIterator,
    Dict,
    Iterator,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
    cast,
)

from .._core import NOT_GIVEN, NotGiven, Request, compact, path_segment, query
from .._errors import MapSocketError
from ..types import (
    BBox,
    Dataset,
    DatasetColumn,
    DatasetColumnType,
    DatasetGeometryType,
    DatasetImport,
    DatasetImportMode,
    Feature,
    FeatureCollection,
    FeatureId,
    FeatureInput,
    FeaturePage,
    FeaturePatch,
    WriteFeaturesResult,
)
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncDatasets", "Datasets", "FeatureFilter", "ImportFile"]

LONG_TIMEOUT = 120.0
"""Uploads and exports wait at least this long per attempt (or the client's timeout, if it's longer)."""

ImportFile = Union[str, "os.PathLike[str]", bytes, bytearray, memoryview, IO[bytes], IO[str]]
"""A path to the file, its bytes, or an open file (binary, or text sent as UTF-8)."""

FeatureFilter = Union[str, Sequence[str]]
"""One ``column:op:value`` filter, or several (all apply): ``["status:eq:open", "rating:gte:4"]``."""

_FINISHED = ("done", "failed")


def _ds(dataset: str) -> str:
    return f"/datasets/{path_segment(dataset)}"


def _feature_path(dataset: str, feature_id: FeatureId) -> str:
    return f"{_ds(dataset)}/features/{path_segment(str(feature_id))}"


def _create(
    name: str,
    geometry_type: Union[DatasetGeometryType, NotGiven],
    description: Union[str, NotGiven],
    columns: Union[Sequence[DatasetColumn], NotGiven],
    tiles: Union[bool, NotGiven],
) -> Request:
    body = compact(
        {
            "name": name,
            "geometryType": geometry_type,
            "description": description,
            "columns": [dict(c) for c in columns] if not isinstance(columns, NotGiven) else columns,
            "tiles": tiles,
        }
    )
    # A create sent twice would answer 409 for a dataset the first attempt made.
    return Request("POST", "/datasets", json=body, unwrap="dataset", retry_unsafe=True)


def _update(
    dataset: str,
    name: Union[str, NotGiven],
    description: Union[str, NotGiven, None],
    tiles: Union[bool, NotGiven],
) -> Request:
    body = compact({"name": name, "description": description, "tiles": tiles})
    return Request("PATCH", _ds(dataset), json=body, unwrap="dataset")


def _add_column(dataset: str, name: str, type: DatasetColumnType) -> Request:
    return Request(
        "POST",
        f"{_ds(dataset)}/columns",
        json={"name": name, "type": type},
        unwrap="dataset",
        retry_unsafe=True,
    )


def _feature_query(
    bbox: Optional[Union[BBox, Sequence[float]]],
    filter: Optional[FeatureFilter],
    properties: Optional[Union[str, Sequence[str]]],
) -> Dict[str, Union[str, List[str]]]:
    """``bbox``, ``filter`` (the name repeated, one per filter) and ``properties`` (comma-separated; ``[]`` sends it
    empty, for no properties)."""
    params: Dict[str, Union[str, List[str]]] = {}
    params.update(query({"bbox": list(bbox) if bbox is not None else None}))
    if filter is not None:
        filters = [filter] if isinstance(filter, str) else [str(f) for f in filter]
        if filters:
            params["filter"] = filters
    if properties is not None:
        params["properties"] = properties if isinstance(properties, str) else ",".join(properties)
    return params


def _list_features(
    dataset: str,
    bbox: Optional[Union[BBox, Sequence[float]]],
    filter: Optional[FeatureFilter],
    properties: Optional[Union[str, Sequence[str]]],
    limit: Optional[int],
    cursor: Optional[str],
    count: Optional[bool],
) -> Request:
    params = _feature_query(bbox, filter, properties)
    params.update(query({"limit": limit, "cursor": cursor, "count": count}))
    return Request("GET", f"{_ds(dataset)}/features", params=params)


def _page(body: Any) -> FeaturePage:
    return cast(FeaturePage, body if isinstance(body, dict) else {})


def _next_cursor(dataset: str, page: FeaturePage, cursor: Optional[str]) -> Optional[str]:
    raw = page.get("nextCursor")
    nxt = None if raw is None else str(raw)
    if nxt is not None and nxt == cursor:
        raise MapSocketError(
            0, "invalid_response", f'The features of "{dataset}" returned the same page twice'
        )
    return nxt or None


def _put_feature(
    dataset: str,
    feature_id: FeatureId,
    geometry: Mapping[str, Any],
    properties: Union[Mapping[str, Any], NotGiven, None],
) -> Request:
    body: Dict[str, Any] = {"type": "Feature", "geometry": dict(geometry)}
    if not isinstance(properties, NotGiven):
        body["properties"] = dict(properties) if properties is not None else None
    return Request("PUT", _feature_path(dataset, feature_id), json=body)


def _patch_feature(
    dataset: str,
    feature_id: FeatureId,
    geometry: Union[Mapping[str, Any], NotGiven],
    properties: Union[Mapping[str, Any], NotGiven],
) -> Request:
    body: Dict[str, Any] = {}
    if not isinstance(geometry, NotGiven):
        body["geometry"] = dict(geometry)
    if not isinstance(properties, NotGiven):
        body["properties"] = dict(properties)
    return Request("PATCH", _feature_path(dataset, feature_id), json=body)


def _write_features(
    dataset: str,
    upsert: Optional[Sequence[FeatureInput]],
    patch: Optional[Sequence[FeaturePatch]],
    delete: Optional[Sequence[FeatureId]],
) -> Request:
    body: Dict[str, Any] = {}
    if upsert is not None:
        body["upsert"] = [{"type": "Feature", **f} for f in upsert]
    if patch is not None:
        body["patch"] = [dict(p) for p in patch]
    if delete is not None:
        body["delete"] = list(delete)
    return Request("POST", f"{_ds(dataset)}/features", json=body)


def _export(
    dataset: str,
    bbox: Optional[Union[BBox, Sequence[float]]],
    filter: Optional[FeatureFilter],
    properties: Optional[Union[str, Sequence[str]]],
    timeout: float,
) -> Request:
    params = _feature_query(bbox, filter, properties)
    return Request("GET", f"{_ds(dataset)}/export", params=params, timeout=timeout)


def _read_file(file: ImportFile, filename: Optional[str]) -> Tuple[bytes, str]:
    """The file's bytes and its name: ``filename``, or else the path's or open file's own name."""
    name = filename
    if isinstance(file, (str, os.PathLike)):
        path = os.fspath(file)
        with open(path, "rb") as f:
            data = f.read()
        name = name or os.path.basename(path)
    elif isinstance(file, (bytes, bytearray, memoryview)):
        data = bytes(file)
    elif hasattr(file, "read"):
        raw = file.read()
        data = raw.encode("utf-8") if isinstance(raw, str) else bytes(raw)
        own = getattr(file, "name", None)
        if not name and isinstance(own, str):
            name = os.path.basename(own)
    else:
        raise MapSocketError(0, "invalid_request", "file must be a path, bytes or an open file")
    if not name:
        raise MapSocketError(
            0,
            "invalid_request",
            "Pass filename= (e.g. 'shops.csv'): its extension tells the API what the file is",
        )
    return data, name


def _import(
    dataset: str,
    data: bytes,
    filename: str,
    mode: Optional[DatasetImportMode],
    id_property: Optional[str],
    layer: Optional[str],
    auto_columns: Optional[bool],
    timeout: float,
) -> Request:
    params = query(
        {
            "filename": filename,
            "mode": mode,
            "idProperty": id_property,
            "layer": layer,
            "autoColumns": auto_columns,
        }
    )
    # An append import sent twice would load the file twice: retried only after 429 rate_limited.
    return Request(
        "POST",
        f"{_ds(dataset)}/import",
        params=params,
        content=data,
        content_type="application/octet-stream",
        unwrap="import",
        retry_unsafe=True,
        timeout=timeout,
    )


def _get_import(dataset: str, import_id: str) -> Request:
    return Request("GET", f"{_ds(dataset)}/imports/{path_segment(import_id)}", unwrap="import")


def _import_id(value: Union[str, Mapping[str, Any]]) -> str:
    return str(value["id"]) if isinstance(value, Mapping) else value


def _wait_timeout(dataset: str, import_id: str, timeout: float) -> MapSocketError:
    return MapSocketError(
        0, "timeout", f'Import {import_id} into "{dataset}" hadn\'t finished after {timeout:g} s'
    )


class Datasets(SyncResource):
    """Hosted datasets (secret key): your features stored by MapSocket, served as live tiles by tilesets
    (:class:`~mapsocket.resources.Tilesets` or the dashboard). Datasets are named in paths, features by your own
    id."""

    def _long(self, timeout: Optional[float]) -> float:
        return timeout if timeout is not None else max(self._t.config.timeout, LONG_TIMEOUT)

    def list(self) -> List[Dataset]:
        """``GET /v1/datasets``."""
        return cast(List[Dataset], self._t.send(Request("GET", "/datasets", unwrap="datasets")) or [])

    def create(
        self,
        *,
        name: str,
        geometry_type: Union[DatasetGeometryType, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        columns: Union[Sequence[DatasetColumn], NotGiven] = NOT_GIVEN,
        tiles: Union[bool, NotGiven] = NOT_GIVEN,
    ) -> Dataset:
        """``POST /v1/datasets``: an empty dataset.

        ``name``: lowercase letters, digits and ``_``, starting with a letter or ``_``, at most 63; also the tile
        layer's name. Leave out ``geometry_type`` for mixed geometry. Up to 50 ``columns``
        (``{"name": "status", "type": "text"}``). ``tiles=True`` serves the dataset's own live vector tiles
        (``tileJsonUrl``, ``tileUrl``, ``eventsUrl``; default off): any key of the project, publishable keys in
        browsers too, then reads every column through them. Retried only after 429 ``rate_limited``.
        """
        return cast(Dataset, self._t.send(_create(name, geometry_type, description, columns, tiles)))

    def get(self, dataset: str) -> Dataset:
        """``GET /v1/datasets/{name}``."""
        return cast(Dataset, self._t.send(Request("GET", _ds(dataset), unwrap="dataset")))

    def update(
        self,
        dataset: str,
        *,
        name: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven, None] = NOT_GIVEN,
        tiles: Union[bool, NotGiven] = NOT_GIVEN,
    ) -> Dataset:
        """``PATCH /v1/datasets/{name}``: rename it (409 ``dataset_in_use`` while a tileset uses it), change its
        description (``None`` clears it), or turn its own tiles on or off (``tiles``). What you leave out stays."""
        return cast(Dataset, self._t.send(_update(dataset, name, description, tiles)))

    def delete(self, dataset: str) -> None:
        """``DELETE /v1/datasets/{name}``: the dataset and every feature in it."""
        self._t.send(Request("DELETE", _ds(dataset)))

    def add_column(self, dataset: str, *, name: str, type: DatasetColumnType) -> Dataset:
        """``POST /v1/datasets/{name}/columns``: ``None`` on every feature so far. Retried only after 429
        ``rate_limited``."""
        return cast(Dataset, self._t.send(_add_column(dataset, name, type)))

    def drop_column(self, dataset: str, column: str) -> Dataset:
        """``DELETE /v1/datasets/{name}/columns/{column}``: the column and its values."""
        req = Request("DELETE", f"{_ds(dataset)}/columns/{path_segment(column)}", unwrap="dataset")
        return cast(Dataset, self._t.send(req))

    def list_features(
        self,
        dataset: str,
        *,
        bbox: Optional[Union[BBox, Sequence[float]]] = None,
        filter: Optional[FeatureFilter] = None,
        properties: Optional[Union[str, Sequence[str]]] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        count: Optional[bool] = None,
    ) -> FeaturePage:
        """``GET /v1/datasets/{name}/features``: one page, in the order features were added.

        ``bbox`` ``(west, south, east, north)``: features whose bounding box overlaps it. ``filter``: one
        ``column:op:value`` string or a list of them (at most 10, all apply), on declared columns, with ops ``eq``,
        ``ne``, ``lt``, ``lte``, ``gt``, ``gte``, ``in`` (a comma list of at most 100; ``\\,`` is a comma in a value),
        ``prefix``, ``contains`` (case-insensitive, text columns) and ``isnull`` / ``notnull`` (no value):
        ``filter=["status:eq:open", "rating:gte:4"]``. A bad one is 400 ``invalid_filter``. ``properties``: only these
        columns in each feature (``[]`` for none; an unknown one is 400 ``invalid_properties``).

        ``limit`` 1-1000, default 100. Pass the page's ``nextCursor`` as ``cursor`` for the next one.
        ``count=True`` adds ``count`` (the matches, whatever the cursor, up to 100,000) and ``countCapped``; with it,
        ``limit=0`` returns the count alone. A filtered read that runs too long is 400 ``filter_too_broad``; when
        too many run at once, 503 ``reads_busy``, which is retried.
        """
        return _page(self._t.send(_list_features(dataset, bbox, filter, properties, limit, cursor, count)))

    def iter_features(
        self,
        dataset: str,
        *,
        bbox: Optional[Union[BBox, Sequence[float]]] = None,
        filter: Optional[FeatureFilter] = None,
        properties: Optional[Union[str, Sequence[str]]] = None,
        limit: Optional[int] = None,
    ) -> Iterator[Feature]:
        """Every feature (in ``bbox``, matching ``filter``), page after page:
        ``for f in client.datasets.iter_features("stores"): ...``."""
        cursor: Optional[str] = None
        while True:
            page = self.list_features(
                dataset, bbox=bbox, filter=filter, properties=properties, limit=limit, cursor=cursor
            )
            yield from page.get("features") or []
            cursor = _next_cursor(dataset, page, cursor)
            if cursor is None:
                return

    def get_feature(self, dataset: str, feature_id: FeatureId) -> Feature:
        """``GET /v1/datasets/{name}/features/{id}``."""
        return cast(Feature, self._t.send(Request("GET", _feature_path(dataset, feature_id))))

    def put_feature(
        self,
        dataset: str,
        feature_id: FeatureId,
        *,
        geometry: Mapping[str, Any],
        properties: Union[Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
    ) -> Feature:
        """``PUT /v1/datasets/{name}/features/{id}``: create or replace one feature. ``geometry`` is GeoJSON in WGS84;
        ``properties`` one value per column (columns left out are ``None``)."""
        return cast(Feature, self._t.send(_put_feature(dataset, feature_id, geometry, properties)))

    def patch_feature(
        self,
        dataset: str,
        feature_id: FeatureId,
        *,
        geometry: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        properties: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
    ) -> Feature:
        """``PATCH /v1/datasets/{name}/features/{id}``: change a feature that's there and return it. The
        ``properties`` it names are set (``None`` clears one) and the rest kept; a ``geometry`` replaces the one
        there. 404 ``not_found`` when there's no such feature."""
        return cast(Feature, self._t.send(_patch_feature(dataset, feature_id, geometry, properties)))

    def delete_feature(self, dataset: str, feature_id: FeatureId) -> None:
        """``DELETE /v1/datasets/{name}/features/{id}``. An id of ``.`` or ``..`` can't go in a URL, so it's
        deleted in a batch."""
        if feature_id in (".", ".."):
            self.write_features(dataset, delete=[feature_id])
            return
        self._t.send(Request("DELETE", _feature_path(dataset, feature_id)))

    def write_features(
        self,
        dataset: str,
        *,
        upsert: Optional[Sequence[FeatureInput]] = None,
        patch: Optional[Sequence[FeaturePatch]] = None,
        delete: Optional[Sequence[FeatureId]] = None,
    ) -> WriteFeaturesResult:
        """``POST /v1/datasets/{name}/features``: up to 1000 upserts, patches and deletes together, in one
        transaction (one bad feature and nothing is written).

        ``upsert`` features are added, or replace the feature with the same id. ``patch`` changes features that are
        there, as :meth:`patch_feature` does: ``{"id": ..., "properties"?: ..., "geometry"?: ...}``; a patch of an id
        that isn't there is 404 ``not_found``. ``delete`` ids that aren't in the dataset are skipped. Patches count
        as ``updated``.
        """
        return cast(WriteFeaturesResult, self._t.send(_write_features(dataset, upsert, patch, delete)))

    def import_file(
        self,
        dataset: str,
        file: ImportFile,
        *,
        filename: Optional[str] = None,
        mode: Optional[DatasetImportMode] = None,
        id_property: Optional[str] = None,
        layer: Optional[str] = None,
        auto_columns: Optional[bool] = None,
        timeout: Optional[float] = None,
    ) -> DatasetImport:
        """``POST /v1/datasets/{name}/import``: queue a file, loaded in one transaction. Follow it with
        :meth:`get_import` or :meth:`wait_for_import`.

        ``file`` is a path, the file's bytes, or an open file; it's sent as the request body. ``filename`` (default:
        the path's or open file's name) says what it is by its extension: ``.geojson``, ``.json``, ``.csv``,
        ``.gpkg``, ``.zip``, ``.kml``, ``.kmz``, ``.fgb``, ``.gml`` or ``.gpx``. ``mode`` defaults to ``upsert``
        with ``id_property``, ``append`` without. ``layer`` picks a layer of a file that has several;
        ``auto_columns=True`` adds a column for each field the dataset doesn't have yet. ``timeout`` is per attempt,
        default the client's timeout or 120 s, whichever is longer.

        Retried only after 429 ``rate_limited`` (the API turned it away unread): an append import sent twice would
        load the file twice.
        """
        data, name = _read_file(file, filename)
        req = _import(dataset, data, name, mode, id_property, layer, auto_columns, self._long(timeout))
        return cast(DatasetImport, self._t.send(req))

    def get_import(self, dataset: str, import_id: str) -> DatasetImport:
        """``GET /v1/datasets/{name}/imports/{id}``."""
        return cast(DatasetImport, self._t.send(_get_import(dataset, import_id)))

    def list_imports(self, dataset: str) -> List[DatasetImport]:
        """``GET /v1/datasets/{name}/imports``: the last 50, newest first."""
        req = Request("GET", f"{_ds(dataset)}/imports", unwrap="imports")
        return cast(List[DatasetImport], self._t.send(req) or [])

    def wait_for_import(
        self,
        dataset: str,
        import_id: Union[str, Mapping[str, Any]],
        *,
        interval: float = 2.0,
        timeout: float = 600.0,
    ) -> DatasetImport:
        """Poll :meth:`get_import` every ``interval`` seconds until the import is ``done`` or ``failed``, and return
        it (check ``status``; a failed one has GDAL's reason in ``message``). Takes an import id or the import
        :meth:`import_file` returned. Raises ``MapSocketError`` code ``timeout`` after ``timeout`` seconds."""
        iid = _import_id(import_id)
        started, waited = time.monotonic(), 0.0
        while True:
            imp = self.get_import(dataset, iid)
            if imp.get("status") in _FINISHED:
                return imp
            if max(waited, time.monotonic() - started) + interval > timeout:
                raise _wait_timeout(dataset, iid, timeout)
            self._t.sleep(interval)
            waited += interval

    def export(
        self,
        dataset: str,
        *,
        bbox: Optional[Union[BBox, Sequence[float]]] = None,
        filter: Optional[FeatureFilter] = None,
        properties: Optional[Union[str, Sequence[str]]] = None,
        timeout: Optional[float] = None,
    ) -> FeatureCollection:
        """``GET /v1/datasets/{name}/export``: the whole dataset, or what ``bbox`` and ``filter`` match, with only
        ``properties`` if given (as for :meth:`list_features`), as one GeoJSON FeatureCollection. A bad query is a 400
        before the download starts. ``timeout`` is per attempt, default the client's timeout or 120 s, whichever is
        longer."""
        req = _export(dataset, bbox, filter, properties, self._long(timeout))
        return cast(FeatureCollection, self._t.send(req))


class AsyncDatasets(AsyncResource):
    """Async version of :class:`Datasets`."""

    def _long(self, timeout: Optional[float]) -> float:
        return timeout if timeout is not None else max(self._t.config.timeout, LONG_TIMEOUT)

    async def list(self) -> List[Dataset]:
        return cast(List[Dataset], await self._t.send(Request("GET", "/datasets", unwrap="datasets")) or [])

    async def create(
        self,
        *,
        name: str,
        geometry_type: Union[DatasetGeometryType, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        columns: Union[Sequence[DatasetColumn], NotGiven] = NOT_GIVEN,
        tiles: Union[bool, NotGiven] = NOT_GIVEN,
    ) -> Dataset:
        return cast(Dataset, await self._t.send(_create(name, geometry_type, description, columns, tiles)))

    async def get(self, dataset: str) -> Dataset:
        return cast(Dataset, await self._t.send(Request("GET", _ds(dataset), unwrap="dataset")))

    async def update(
        self,
        dataset: str,
        *,
        name: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven, None] = NOT_GIVEN,
        tiles: Union[bool, NotGiven] = NOT_GIVEN,
    ) -> Dataset:
        return cast(Dataset, await self._t.send(_update(dataset, name, description, tiles)))

    async def delete(self, dataset: str) -> None:
        await self._t.send(Request("DELETE", _ds(dataset)))

    async def add_column(self, dataset: str, *, name: str, type: DatasetColumnType) -> Dataset:
        return cast(Dataset, await self._t.send(_add_column(dataset, name, type)))

    async def drop_column(self, dataset: str, column: str) -> Dataset:
        req = Request("DELETE", f"{_ds(dataset)}/columns/{path_segment(column)}", unwrap="dataset")
        return cast(Dataset, await self._t.send(req))

    async def list_features(
        self,
        dataset: str,
        *,
        bbox: Optional[Union[BBox, Sequence[float]]] = None,
        filter: Optional[FeatureFilter] = None,
        properties: Optional[Union[str, Sequence[str]]] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        count: Optional[bool] = None,
    ) -> FeaturePage:
        return _page(
            await self._t.send(_list_features(dataset, bbox, filter, properties, limit, cursor, count))
        )

    async def iter_features(
        self,
        dataset: str,
        *,
        bbox: Optional[Union[BBox, Sequence[float]]] = None,
        filter: Optional[FeatureFilter] = None,
        properties: Optional[Union[str, Sequence[str]]] = None,
        limit: Optional[int] = None,
    ) -> AsyncIterator[Feature]:
        """``async for f in client.datasets.iter_features("stores"): ...``"""
        cursor: Optional[str] = None
        while True:
            page = await self.list_features(
                dataset, bbox=bbox, filter=filter, properties=properties, limit=limit, cursor=cursor
            )
            for feature in page.get("features") or []:
                yield feature
            cursor = _next_cursor(dataset, page, cursor)
            if cursor is None:
                return

    async def get_feature(self, dataset: str, feature_id: FeatureId) -> Feature:
        return cast(Feature, await self._t.send(Request("GET", _feature_path(dataset, feature_id))))

    async def put_feature(
        self,
        dataset: str,
        feature_id: FeatureId,
        *,
        geometry: Mapping[str, Any],
        properties: Union[Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
    ) -> Feature:
        return cast(Feature, await self._t.send(_put_feature(dataset, feature_id, geometry, properties)))

    async def patch_feature(
        self,
        dataset: str,
        feature_id: FeatureId,
        *,
        geometry: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        properties: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
    ) -> Feature:
        return cast(Feature, await self._t.send(_patch_feature(dataset, feature_id, geometry, properties)))

    async def delete_feature(self, dataset: str, feature_id: FeatureId) -> None:
        if feature_id in (".", ".."):
            await self.write_features(dataset, delete=[feature_id])
            return
        await self._t.send(Request("DELETE", _feature_path(dataset, feature_id)))

    async def write_features(
        self,
        dataset: str,
        *,
        upsert: Optional[Sequence[FeatureInput]] = None,
        patch: Optional[Sequence[FeaturePatch]] = None,
        delete: Optional[Sequence[FeatureId]] = None,
    ) -> WriteFeaturesResult:
        return cast(WriteFeaturesResult, await self._t.send(_write_features(dataset, upsert, patch, delete)))

    async def import_file(
        self,
        dataset: str,
        file: ImportFile,
        *,
        filename: Optional[str] = None,
        mode: Optional[DatasetImportMode] = None,
        id_property: Optional[str] = None,
        layer: Optional[str] = None,
        auto_columns: Optional[bool] = None,
        timeout: Optional[float] = None,
    ) -> DatasetImport:
        """See :meth:`Datasets.import_file`. A path or open file is read before the upload starts."""
        data, name = _read_file(file, filename)
        req = _import(dataset, data, name, mode, id_property, layer, auto_columns, self._long(timeout))
        return cast(DatasetImport, await self._t.send(req))

    async def get_import(self, dataset: str, import_id: str) -> DatasetImport:
        return cast(DatasetImport, await self._t.send(_get_import(dataset, import_id)))

    async def list_imports(self, dataset: str) -> List[DatasetImport]:
        req = Request("GET", f"{_ds(dataset)}/imports", unwrap="imports")
        return cast(List[DatasetImport], await self._t.send(req) or [])

    async def wait_for_import(
        self,
        dataset: str,
        import_id: Union[str, Mapping[str, Any]],
        *,
        interval: float = 2.0,
        timeout: float = 600.0,
    ) -> DatasetImport:
        iid = _import_id(import_id)
        started, waited = time.monotonic(), 0.0
        while True:
            imp = await self.get_import(dataset, iid)
            if imp.get("status") in _FINISHED:
                return imp
            if max(waited, time.monotonic() - started) + interval > timeout:
                raise _wait_timeout(dataset, iid, timeout)
            await self._t.sleep(interval)
            waited += interval

    async def export(
        self,
        dataset: str,
        *,
        bbox: Optional[Union[BBox, Sequence[float]]] = None,
        filter: Optional[FeatureFilter] = None,
        properties: Optional[Union[str, Sequence[str]]] = None,
        timeout: Optional[float] = None,
    ) -> FeatureCollection:
        req = _export(dataset, bbox, filter, properties, self._long(timeout))
        return cast(FeatureCollection, await self._t.send(req))
