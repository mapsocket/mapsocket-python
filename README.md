# MapSocket Python SDK

The official Python client for the [MapSocket](https://mapsocket.com) API: geofencing, trips, location
context, place search and elevation. Sync and async clients, typed responses, automatic retries, and
webhook signature verification.

- Python 3.10+
- One dependency: [httpx](https://www.python-httpx.org/)
- Full API reference: https://mapsocket.com/docs/api/

## Install

```bash
pip install mapsocket
```

## Quick start

Create a secret key (`sk_live_…`) in the MapSocket dashboard. Secret keys are for servers only: never put one
in an app or a browser.

```python
from mapsocket import MapSocket

client = MapSocket(secret_key="sk_live_example")  # or set MAPSOCKET_SECRET_KEY

# A 150 m circle around a store. PUT creates or replaces, so this is safe to run twice.
client.geofences.upsert(
    "store",
    "lisbon-baixa",
    type="circle",
    center=(38.7101, -9.1405),  # (latitude, longitude)
    radius=150,
    description="Baixa store",
)

# Record a location. The response says which geofences, place, country and state the user is in,
# and which events this update fired.
result = client.track(user_id="driver-42", latitude=38.7102, longitude=-9.1404, accuracy=10)
for event in result["events"]:
    print(event["type"])  # e.g. "user.entered_geofence"
```

Coordinates you pass as arguments are always `(latitude, longitude)`. GeoJSON in requests and responses keeps
GeoJSON's own order, `[longitude, latitude]`.

### Async

```python
import asyncio
from mapsocket import AsyncMapSocket


async def main() -> None:
    async with AsyncMapSocket(secret_key="sk_live_example") as client:
        result = await client.track(user_id="driver-42", latitude=38.7102, longitude=-9.1404)
        print(result["geofences"])


asyncio.run(main())
```

`AsyncMapSocket` has exactly the same methods as `MapSocket`; await each call.

## What's covered

| Call | Endpoint |
|---|---|
| `client.track(user_id=, latitude=, longitude=, ...)` | `POST /v1/track` |
| `client.context(lat, lng)` | `GET /v1/context` |
| `client.search_places(lat, lng, radius=, limit=, chains=, categories=)` | `GET /v1/search/places` |
| `client.elevation([(lat, lng), ...], units="m" \| "ft")` | `GET /v1/elevation` (1-100 points) |
| `client.elevation_profile(line=[(lat, lng), ...] \| polyline=, precision=, samples= \| spacing=, units=)` | `POST /v1/elevation/profile` |
| `client.geofences.list / create / get / upsert / delete` | `/v1/geofences`, `/v1/geofences/{tag}/{externalId}` |
| `client.geofences.import_geojson(fc, tag=...)` / `import_csv(text)` | `POST /v1/geofences/import` |
| `client.geofences.search(lat, lng, radius=, tags=, limit=)` | `GET /v1/search/geofences` |
| `client.geofences.check([(lat, lng), ...], tag=)` | `POST /v1/geofences/check` |
| `client.geofences.check_point(tag, external_id, lat, lng)` | `GET /v1/geofences/{tag}/{externalId}/check` |
| `client.geofences.list_users(tag, external_id)` | `GET /v1/geofences/{tag}/{externalId}/users` |
| `client.geofences.refresh(tag, external_id)` (isochrones) | `POST /v1/geofences/{tag}/{externalId}/refresh` |
| `client.geofences.refresh_isochrones(tag=, after=, computed_before=, limit=)` | `POST /v1/geofences/refresh-isochrones` |
| `client.trips.list / create / get / update / delete` (`create(stops=[...])` for a trip with stops) | `/v1/trips`, `/v1/trips/{id}` |
| `client.trips.skip_stop(id, index)` | `POST /v1/trips/{id}/stops/{index}/skip` |
| `client.events.list / get / delete / verify` | `/v1/events`, `/v1/events/{id}`, `/v1/events/{id}/verification` |
| `client.users.list / get / delete / search` | `/v1/users`, `/v1/users/{userId}`, `/v1/search/users` |
| `client.beacons.list / create / get / upsert / delete` | `/v1/beacons`, `/v1/beacons/{tag}/{externalId}` |
| `client.places.list / create / delete` | `/v1/places`, `/v1/places/{id}` |
| `client.fraud.block(user_ids, duration_ms=, description=)` / `unblock(user_ids)` | `POST /v1/fraud/block`, `/v1/fraud/unblock` |
| `client.fraud.check(latitude=, longitude=, user_id=, ...)` (the fields `track` takes; paid plans) | `POST /v1/fraud/check` |
| `client.fraud.get_user(user_id)` | `GET /v1/fraud/users/{userId}` |
| `client.fraud.list_signals(user_id=, code=, since=, before=, limit=)` | `GET /v1/fraud/signals` |
| `client.fraud.challenge(platform=, user_id=, device_id=)` (either key; paid plans) | `POST /v1/fraud/challenge` |
| `client.fraud.attest(platform=, user_id=, device_id=, nonce=, token=, key_id=, attestation=, assertion=)` (either key; paid plans) | `POST /v1/fraud/attest` |
| `client.datasets.list / create / get / update / delete` (`create`/`update(tiles=)` turns its own tiles on or off) | `/v1/datasets`, `/v1/datasets/{name}` |
| `client.datasets.add_column(name, name=, type=)` / `drop_column(name, column)` | `/v1/datasets/{name}/columns…` |
| `client.datasets.list_features(name, bbox=, filter=, properties=, limit=, cursor=, count=)` / `iter_features(name, bbox=, filter=, properties=, limit=)` (every page) | `GET /v1/datasets/{name}/features` |
| `client.datasets.get_feature(name, id)` / `put_feature(name, id, geometry=, properties=)` / `patch_feature(name, id, geometry=, properties=)` / `delete_feature(name, id)` | `/v1/datasets/{name}/features/{id}` |
| `client.datasets.write_features(name, upsert=, patch=, delete=)` (up to 1000, one transaction) | `POST /v1/datasets/{name}/features` |
| `client.datasets.import_file(name, file, filename=, mode=, id_property=, layer=, auto_columns=)` | `POST /v1/datasets/{name}/import` |
| `client.datasets.get_import(name, id)` / `list_imports(name)` / `wait_for_import(name, id)` | `/v1/datasets/{name}/imports…` |
| `client.datasets.export(name, bbox=, filter=, properties=)` | `GET /v1/datasets/{name}/export` |
| `client.tilesets.list / create / get / update / delete / deploy` | `/v1/tilesets`, `/v1/tilesets/{name}`, `/v1/tilesets/{name}/deploy` |
| `client.tilesets.build / list_builds / cancel_build` | `/v1/tilesets/{name}/build`, `/v1/tilesets/{name}/builds…` |
| `client.georef.list / upload / get / update / delete` | `/v1/georef/maps`, `/v1/georef/maps/{id}` |
| `client.georef.publish(id)` / `wait_for_publish(id)` (polls until ready or failed) | `POST /v1/georef/maps/{id}/publish`, `GET /v1/georef/maps/{id}` |
| `client.georef.image(id, to=)` / `download(id, to=)` (bytes, or written to a path or file) | `GET /v1/georef/maps/{id}/image`, `/download` |

Pass the end user's IP as `ip=` to `track()` and `fraud.check()` so the network signals (Tor, datacenter, IP country)
run on their address rather than your server's. Without it, those signals are skipped. They run on paid plans once
the project turns on network signals in its fraud settings. MapSocket keeps only facts derived from the IP
(returned as `fraud["network"]`), never the address.

Pass the device's IANA time zone as `time_zone=` (e.g. `"Europe/Lisbon"`, at most 64 characters) to `track()` and
`fraud.check()` for the time-zone signal (`fraud_timezone_mismatch`), which compares it
with the zone at the coordinate. A name the API doesn't know is ignored (no signal); one over 64 characters is
refused with 400 `invalid_input`.

Device attestation (Play Integrity on Android, App Attest on iOS) normally runs inside the MapSocket mobile SDKs.
`fraud.challenge()` and `fraud.attest()` are for relaying it through your server for your own app: get a nonce, have
the app produce a token (Android, `token=`) or an attestation or assertion (iOS, `key_id=` with `attestation=` the
first time, then `assertion=`) with it, and send that back. The verdict is stored for the device and returned as
`fraud["device"]` (`{"platform", "verdict", "attestedAt", "expiresAt"}`, or `None`), and a failed verdict raises
`fraud_integrity_failed` or `fraud_attestation_failed`. Both need a paid plan and attestation turned on and set up in
the project's fraud settings, else 402 `plan_limit`, 409 `attestation_off` or `attestation_not_configured`. A nonce
is single use and lasts 5 minutes: `attest()` answers 400 `invalid_nonce` for a used or expired one, and the fix is a
new `challenge()`. For that reason `attest()` isn't retried after an error that may have reached the API (a timeout,
network error or 5xx), only after 429 `rate_limited`. Other errors: 400
`invalid_attestation`, 409 `attestation_key_unknown` and 429 `rate_limited` (10 challenges a minute per device).

Arguments are snake_case keywords; the SDK sends the API's camelCase JSON. Responses are plain dicts with the
API's camelCase keys, typed as `TypedDict`s (`mapsocket.types.Geofence`, `Trip`, `GeoEvent`, `TrackedUser`, ...)
so your editor and mypy know the fields. Single-object responses are unwrapped (`client.geofences.get(...)`
returns the geofence, not `{"geofence": ...}`); lists come back as Python lists.

To send JSON `null` (for example to clear a trip's scheduled arrival), pass `None`. Arguments you leave out are
not sent at all.

```python
client.trips.update("order-1001", status="started", scheduled_arrival_at=None)
```

Datetime arguments accept `datetime` objects (naive ones are treated as UTC) or RFC 3339 strings.

### Hosted datasets

Datasets hold your own features (GeoJSON with your own `id`, a string or an integer), stored by MapSocket and served
as live tiles by [tilesets](#tilesets); tiles follow every write. Every dataset call needs a secret key
(a publishable key gets 403 `secret_key_required`). Datasets are named in paths, like geofence tags.

```python
client.datasets.create(name="stores", geometry_type="Point", columns=[{"name": "status", "type": "text"}])
client.datasets.write_features(
    "stores",
    upsert=[
        {
            "id": "store-17",
            "geometry": {"type": "Point", "coordinates": [2.3522, 48.8566]},
            "properties": {"status": "open"},
        }
    ],
)
client.datasets.patch_feature("stores", "store-17", properties={"status": "closed"})  # the rest is kept
for store in client.datasets.iter_features("stores", bbox=(2, 48, 3, 49), filter="status:eq:open"):
    print(store["id"])
page = client.datasets.list_features("stores", filter=["status:eq:open"], count=True, limit=0)
print(page["count"])  # up to 100,000 (countCapped says when it stopped there)

job = client.datasets.import_file("stores", "shops.csv", id_property="name")  # a path, bytes or an open file
job = client.datasets.wait_for_import("stores", job)  # polls until "done" or "failed"
print(job["status"], job["result"] or job["message"])
```

`import_file` sends the file as the request body, with `filename` (default: the path's or open file's name) telling
the API what it is by its extension (`.geojson`, `.json`, `.csv`, `.gpkg`, `.zip`, `.kml`, `.kmz`, `.fgb`, `.gml`,
`.gpx`). Text you have in memory goes as bytes: `import_file("stores", csv.encode(), filename="shops.csv")`. Imports
and `export` wait at least 2 minutes per attempt (`timeout=` to change it). `wait_for_import` polls every 2 seconds
for up to 10 minutes (`interval=`, `timeout=`); it returns a failed import rather than raising, so check `status`.

Feature reads (`list_features`, `iter_features`) and `export` take the same `bbox`, `filter` and `properties`. A
`filter` is `column:op:value` on a declared column, or a list of them (at most 10, all apply). Ops: `eq`, `ne` (also
matches features with no value), `lt`, `lte`, `gt`, `gte`, `in` (a comma list of at most 100; `\,` is a comma inside
a value, `\\` a backslash), `prefix` and `contains` (text columns, case-insensitive), and `isnull` / `notnull` (no
value). Values are typed by the column: `true`/`false` for booleans, ISO 8601 for timestamps. A bad filter is 400
`invalid_filter`. `properties=["name", "status"]` returns only those columns (`[]` for none; an unknown one is 400
`invalid_properties`). `count=True` adds `count` and `countCapped` to a page; `limit=0` with it returns only the
count. A filtered read that runs too long is 400 `filter_too_broad`; while too many run at once, 503 `reads_busy`,
which the SDK retries.

A dataset can serve its own live vector tiles, with no tileset: `create(..., tiles=True)` or `update(name,
tiles=True)` fills in `tileJsonUrl`, `tileUrl` and `eventsUrl` (`None` while off, the default). Once on, any key of
the project, publishable keys in browsers too, reads every column and feature id through them; a tileset is the way
to serve only some columns. `tilesStatus` is `off`, `live` or `quarantined` (paused after crashes of the tile server,
with `tilesStatusReason` and `tilesQuarantinedUntil`). Every dataset also has `featuresUrl`, its GeoJSON endpoint.

`write_features` takes up to 1000 upserts, patches and deletes together, in one transaction. A patch,
`{"id": ..., "properties"?: ..., "geometry"?: ...}`, changes a feature that's there as `patch_feature` does: the
properties it names are set (`None` clears one), the rest kept. Patching an id that isn't there is 404 `not_found`. Ids and names of `.` or `..`
are refused with `invalid_request` before anything is sent (URLs resolve them, escaped or not, so the request would
reach another endpoint); `delete_feature` deletes such an id in a batch instead. Everything else in a path is
percent-encoded.

### Tilesets

A tileset serves hosted datasets as vector tiles, one layer per dataset, made when they're first asked for. Every
call needs a secret key, and tilesets are named in paths. Tile sources over your own database (Enterprise) stay in
the dashboard: by name they answer 400 `dashboard_only`, and `list()` leaves them out.

```python
result = client.tilesets.create(
    name="stores-live",
    layers=[{"dataset": "stores", "properties": ["status"], "derivedPoints": ["point_on_surface"]}],
    max_zoom=16,
)
tileset = result["tileset"]
if "deployError" in result:  # made, but its worker couldn't start: try again
    tileset = client.tilesets.deploy("stores-live")
print(tileset["tileJsonUrl"], tileset["layerNames"])  # give a map the TileJSON URL with ?key=pk_live_…

try:
    client.tilesets.update("stores-live", layers=[{"dataset": "stores"}, {"dataset": "roads"}])
except MapSocketError as err:
    if err.code != ErrorCode.WORKER_UNAVAILABLE:
        raise
    client.tilesets.deploy("stores-live")  # the edit was saved; this applies it
```

A layer is `{"dataset", "properties"?, "minZoom"?, "maxZoom"?, "simplifyTolerance"?, "derivedPoints"?}`; leave out
`properties` for every column, or send `[]` for none. New layers reach a running tileset by restarting its worker; if
that can't happen yet the change is saved and `update()` raises 503 `worker_unavailable`, which isn't retried. A taken
name is 409 `conflict`; over the plan's tilesets or layers, 402 `plan_limit`. A tileset's `tilesStatus` is `live`,
`quarantined` (its tiles paused after crashes of the tile server, with `tilesStatusReason` and
`tilesQuarantinedUntil`), or `None` while it isn't live (see `status`).

Pre-built tiles (Starter and up, within the plan's builds): `update(name, tiles="built")` has MapSocket build the
whole tileset into a file and serve that, still following every write; it's served on demand until the first build
is in. The tileset then has `tilesMode`, `build` (its open or last build), `builtAt` and `builtBytes`. `build(name)`
builds it again now (or returns the open build), `list_builds(name)` gives the last 20, `cancel_build(name, id)`
stops an open one, and `tiles="on_demand"` turns them off. Errors: 402 `plan_limit` (the plan's built tilesets,
builds a month or space), 400 `not_built` (pre-built tiles off), 409 `not_running` (paused or failed: `deploy` it),
429 `build_backoff` after two failed builds in a row (`retry_after`; not retried). `build` is retried only after 429
`rate_limited`: after a timeout or 5xx the build may have been queued, so check `list_builds` before calling again.

```python
client.tilesets.update("stores-live", tiles="built")
build = client.tilesets.build("stores-live")  # {"id": ..., "status": "queued", ...}
last = client.tilesets.list_builds("stores-live")[0]  # last["status"] == "done" once it's served
```

### Georeferenced maps

Upload a scanned map, site plan or aerial photo, match points on it to coordinates, and publish it as raster tiles
and a Cloud-Optimized GeoTIFF. Secret key only; a key reaches only its own project's maps.

```python
m = client.georef.upload("harbour-1890.tif", name="Harbour 1890")  # a path, bytes or a binary file
client.georef.update(
    m["id"],
    gcps=[
        {"id": "a", "pixel": [412, 388], "lngLat": [-9.1427, 38.7069]},
        {"id": "b", "pixel": [7511, 402], "lngLat": [-9.1285, 38.7072]},
        {"id": "c", "pixel": [3920, 5610], "lngLat": [-9.1360, 38.6981]},
    ],
    transform="polynomial1",
    crop_pixels=[(120, 90), (7890, 90), (7890, 5910), (120, 5910)],
)
m = client.georef.wait_for_publish(client.georef.publish(m["id"]))  # polls until "ready" or "failed"
if m["status"] == "ready":
    client.georef.download(m["id"], "harbour-1890-3857.tif")  # streamed to the file
preview = client.georef.image(m["id"])  # the preview's bytes
```

`upload()` sends multipart/form-data (`file`, `name`). The image is read into memory first, so a 429 `rate_limited`
can be retried with the same body; it's the only error an upload is retried after, since each upload makes a new map.
Images over 200 MB raise `payload_too_large` before anything is sent. Uploads wait at least 15 minutes per attempt,
downloads 2 (`timeout=` to change it). `image()` and `download()` return the bytes, or with `to=` (a path or a binary
file) write them as they arrive and return the byte count; a path is written as `<path>.part` and renamed when
complete. A download is retried only before its body starts. `download()` is 404 `not_published` until the map has
been published. Preview pixels divided by the map's `previewScale` give the `pixel` values `gcps` take.

### Elevation profiles

```python
profile = client.elevation_profile(line=[(45.8326, 6.8652), (45.9237, 6.8694)], samples=50, units="ft")
print(profile["length"], profile["ascent"], profile["descent"])  # length in meters; the rest in feet
for p in profile["elevations"]:
    print(p["distance"], p["elevation"])  # None where there's no data
```

`line` is `(latitude, longitude)` pairs or a GeoJSON LineString (2-1,000 points); `polyline=` takes a Google encoded
polyline instead (`precision=` 5 or 6). Sample with `samples=` (2-100, default 100) or `spacing=` meters, not both.
One API call per request.

### Isochrone refreshes

`client.geofences.refresh(tag, external_id)` recomputes one isochrone from its stored center, minutes and mode
(`isochroneComputedAt` says when it last was). `refresh_isochrones()` does up to 25 per call; pass `next` back as
`after` until it's `None`:

```python
after = None
while True:
    page = client.geofences.refresh_isochrones(
        tag="store", after=after, computed_before="2026-12-01T00:00:00Z"
    )
    for f in page["failed"]:
        print(f["externalId"], f["error"]["code"])  # keeps its old polygon
    if page["next"] is None or page["stopped"] not in (None, "time_limit"):
        break  # done, or out of allowance / routing down: try later
    after = page["next"]
```

Each recompute is an API call and one of the project's 1,000 an hour (then 429 `rate_limited` with `retry_after`).
Errors: 409 `not_isochrone`, `geofence_changed` or `refresh_running` (one bulk call per project at a time), 502
`routing_unavailable` (the polygon stays). Both calls are retried only after 429 `rate_limited`, never after a
timeout or 5xx, since the first attempt may have recomputed (and been charged for) isochrones. `refresh()` waits at
least 30 seconds and `refresh_isochrones()` at least 60 (the API works for up to 20 seconds, then finishes the
isochrone it's on); `timeout=` changes it.

### Trips with stops

```python
result = client.trips.create(
    external_id="route-7",
    user_id="courier-118",
    stops=[
        {"location": (38.7101, -9.1405), "radius": 50, "externalId": "drop-1"},
        {"geofenceTag": "store", "geofenceExternalId": "baixa"},
    ],
)  # secret key
trip = result["trip"]
print(trip["currentStopIndex"], [s["status"] for s in trip["stops"]])
client.trips.skip_stop("route-7", 0)  # the next stop becomes current
```

Up to 25 stops, each a geofence or a point (`location` as `(latitude, longitude)` or a GeoJSON Point, `radius` in
meters, default 100); the last one is the destination. As the user reaches each one, MapSocket sends
`user.approaching_trip_stop` and `user.arrived_at_trip_stop` (`EventType.APPROACHING_TRIP_STOP`,
`ARRIVED_AT_TRIP_STOP`); `mapsocket.types.trip_stop_data(event)` returns their `data` (`stopIndex`, `stopCount`,
`stop`). `skip_stop()` is retried only after 429 `rate_limited`.

### Project and task ids

```python
client.geofences.upsert(
    "zones",
    "z1",
    type="circle",
    center=(38.7101, -9.1405),
    radius=150,
    external_project_id="proj-17",
    external_task_id="task-204",
)
zones = client.geofences.list(external_project_id="proj-17", external_task_id="task-204")

trip = client.trips.create(  # secret key
    external_id="order-1041",
    user_id="courier-118",
    external_project_id="proj-17",
    external_task_id="task-204",
)["trip"]
active = client.trips.list(external_project_id="proj-17", status=["started", "approaching"])
events = client.events.list(trip_id=trip["id"])
```

Your own project and task ids, 1-128 characters each, both or neither, on a geofence or a trip. Each pair can have
one geofence, and one active trip: a pair another geofence has, or starting another user's trip for it while one is
still active, raises 409 `task_taken` (`ErrorCode.TASK_TAKEN`; completed, canceled and expired trips don't count). On
a trip they're secret key only (a publishable key gets 403 `secret_key_required`, and can't restart a trip linked
to a task either). Geofences and trips have
`externalProjectId` and `externalTaskId` (`None` when not set); events and users carry them in `geofence` / `trip`
when set. `geofences.list` and `trips.list` filter by them. In a geofence import they're CSV columns or GeoJSON
feature properties. `events.list(trip_id=)` takes the trip's MapSocket id,
not your `external_id`; `events.list(external_project_id=, external_task_id=)` matches events at a geofence or on a
trip with them.

### Listing

List endpoints return up to `limit` items, newest first (default 100, max 1000; trips default 500). The API has
no cursors; to go further back, filter by time, for example `client.events.list(created_before=oldest["createdAt"])`.

## Errors

Every failed call raises `mapsocket.MapSocketError`:

```python
from mapsocket import MapSocketError

try:
    client.geofences.get("store", "nope")
except MapSocketError as err:
    print(err.status, err.code, err.message, err.retry_after)
    # 404 not_found Geofence not found None
```

| `status` | `code` (examples) |
|---|---|
| 400 | `invalid_input`, `bad_request`, `invalid_filter`, `invalid_properties`, `filter_too_broad`, `invalid_feature`, `not_built` |
| 401 | `invalid_key` |
| 402 | `plan_limit` |
| 403 | `secret_key_required`, `origin_not_allowed`, `hosted_datasets_unavailable` |
| 404 | `not_found`, `not_published` |
| 409 | `conflict`, `dataset_exists`, `dataset_in_use`, `not_isochrone`, `geofence_changed`, `refresh_running`, `trip_changed`, `not_running` |
| 413 | `payload_too_large` |
| 429 | `rate_limited` (with `retry_after`), `monthly_quota_exceeded`, `build_backoff` (with `retry_after`) |
| 502 / 503 | `routing_unavailable`, `worker_unavailable`, `busy`, `reads_busy` |
| 0 | `network_error`, `timeout` (no response arrived), `invalid_request` and `payload_too_large` (refused by the SDK) |

`mapsocket.ErrorCode` lists the known codes as a `str` enum: `err.code == ErrorCode.WORKER_UNAVAILABLE`.

## Retries and timeouts

The SDK retries up to 3 times, with exponential backoff and jitter, on:

- `429` with code `rate_limited` (waiting the `Retry-After` seconds the API sends),
- `502`, `503`, `504`,
- network errors and timeouts.

It never retries other 4xx responses or `monthly_quota_exceeded`. Calls that aren't safe to send twice are retried
only after `429 rate_limited`, which the API sends before doing anything: `fraud.attest()` (its nonce is single
use), `datasets.create()`, `datasets.add_column()` and `datasets.import_file()` (an append import sent twice would
load the file twice), `tilesets.create()`, `tilesets.build()`, `georef.upload()` and `georef.publish()`, `trips.skip_stop()`,
`geofences.refresh()` and `geofences.refresh_isochrones()`. After a timeout, network error or 5xx the first attempt may have worked, so those
are raised. A 503 `worker_unavailable` (a tileset edit saved but not applied yet) is never retried. A `Retry-After` over 60 seconds is not waited
out; the error is raised with `retry_after` set so you can schedule the retry yourself.

```python
client = MapSocket(
    secret_key="sk_live_example",
    base_url="https://api.mapsocket.com",  # default
    timeout=10.0,  # seconds per attempt, default 10
    max_retries=3,  # default 3; 0 turns retries off
)
```

You can also pass your own `httpx.Client` / `httpx.AsyncClient` as `http_client=` (for proxies or custom
transports). The SDK won't close a client you pass in.

## Webhooks

MapSocket POSTs each event to your webhook URL with two headers:

```
mapsocket-event: user.entered_geofence
mapsocket-signature: t=1765432100,v1=<hex HMAC-SHA256>
```

`verify_webhook` checks the signature against your webhook's secret (constant-time), rejects deliveries older or
newer than `tolerance_seconds` (default 300), and returns the parsed event. Pass the **raw** request body:
parsing and re-serialising the JSON changes the bytes and the signature won't match.

```python
from mapsocket import verify_webhook, WebhookVerificationError

event = verify_webhook(raw_body, signature_header, secret, tolerance_seconds=300)
# {"id": "evt_…", "type": "user.entered_geofence", "createdAt": "…", "projectId": "…", "event": {…}, "user": {…}}
```

`WebhookVerificationError` (a `MapSocketError` subclass, `status` 400) has `code` `invalid_signature_header`,
`invalid_signature`, `signature_expired` or `invalid_payload`.

### Flask

```python
import os
from flask import Flask, abort, request
from mapsocket import EventType, WebhookVerificationError, verify_webhook

app = Flask(__name__)
SECRET = os.environ["MAPSOCKET_WEBHOOK_SECRET"]


@app.post("/webhooks/mapsocket")
def mapsocket_webhook():
    try:
        event = verify_webhook(request.get_data(), request.headers.get("mapsocket-signature"), SECRET)
    except WebhookVerificationError as err:
        abort(400, err.message)

    if event["type"] == EventType.ENTERED_GEOFENCE:
        print(event["event"]["userId"], "entered", event["event"]["geofence"]["externalId"])
    return "", 204
```

### FastAPI

```python
import os
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, Request, Response
from mapsocket import EventType, WebhookVerificationError, verify_webhook

app = FastAPI()
SECRET = os.environ["MAPSOCKET_WEBHOOK_SECRET"]


@app.post("/webhooks/mapsocket", status_code=204)
async def mapsocket_webhook(
    request: Request, mapsocket_signature: Optional[str] = Header(default=None)
) -> Response:
    try:
        event = verify_webhook(await request.body(), mapsocket_signature, SECRET)
    except WebhookVerificationError as err:
        raise HTTPException(status_code=400, detail=err.message) from err

    if event["type"] == EventType.ARRIVED_AT_TRIP_DESTINATION:
        print("arrived:", event["event"]["trip"])
    return Response(status_code=204)
```

### Event types

`mapsocket.EventType` lists the known types (`ENTERED_GEOFENCE`, `EXITED_GEOFENCE`, `DWELLED_IN_GEOFENCE`,
`ENTERED_PLACE`, `EXITED_PLACE`, `ENTERED_REGION_COUNTRY`, `EXITED_REGION_COUNTRY`, `ENTERED_REGION_STATE`,
`EXITED_REGION_STATE`, `ENTERED_BEACON`, `EXITED_BEACON`, `STARTED_TRIP`, `UPDATED_TRIP`,
`APPROACHING_TRIP_DESTINATION`, `ARRIVED_AT_TRIP_DESTINATION`, `ARRIVED_AT_WRONG_TRIP_DESTINATION`,
`APPROACHING_TRIP_STOP`, `ARRIVED_AT_TRIP_STOP`, `STOPPED_TRIP`, `FAILED_FRAUD_CHECK`, `BLOCKED`, `UNBLOCKED`). Events carry `type` as a plain string, so new types never break parsing; compare with `==`, or
use `EventType.parse(value)`, which returns the raw string for types the SDK doesn't know yet.
`mapsocket.FraudLevel` and `mapsocket.FraudSignalCode` work the same way for a fraud result's `level` and signal
codes.

## Examples

See [`examples/`](examples/): a quick start, the async client, trips, and Flask / FastAPI webhook receivers.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check .
mypy
pytest
```

Tests mock HTTP with [respx](https://lundberg.github.io/respx/); they never call the live API.

## License

MIT. See [LICENSE](LICENSE).
