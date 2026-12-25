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
| `client.geofences.list / create / get / upsert / delete` | `/v1/geofences`, `/v1/geofences/{tag}/{externalId}` |
| `client.geofences.import_geojson(fc, tag=...)` / `import_csv(text)` | `POST /v1/geofences/import` |
| `client.geofences.search(lat, lng, radius=, tags=, limit=)` | `GET /v1/search/geofences` |
| `client.geofences.check([(lat, lng), ...], tag=)` | `POST /v1/geofences/check` |
| `client.geofences.check_point(tag, external_id, lat, lng)` | `GET /v1/geofences/{tag}/{externalId}/check` |
| `client.geofences.list_users(tag, external_id)` | `GET /v1/geofences/{tag}/{externalId}/users` |
| `client.trips.list / create / get / update / delete` | `/v1/trips`, `/v1/trips/{id}` |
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
| `client.datasets.list / create / get / update / delete` | `/v1/datasets`, `/v1/datasets/{name}` |
| `client.datasets.add_column(name, name=, type=)` / `drop_column(name, column)` | `/v1/datasets/{name}/columns…` |
| `client.datasets.list_features(name, bbox=, limit=, cursor=)` / `iter_features(name, bbox=, limit=)` (every page) | `GET /v1/datasets/{name}/features` |
| `client.datasets.get_feature(name, id)` / `put_feature(name, id, geometry=, properties=)` / `delete_feature(name, id)` | `/v1/datasets/{name}/features/{id}` |
| `client.datasets.write_features(name, upsert=, delete=)` (up to 1000, one transaction) | `POST /v1/datasets/{name}/features` |
| `client.datasets.import_file(name, file, filename=, mode=, id_property=, layer=, auto_columns=)` | `POST /v1/datasets/{name}/import` |
| `client.datasets.get_import(name, id)` / `list_imports(name)` / `wait_for_import(name, id)` | `/v1/datasets/{name}/imports…` |
| `client.datasets.export(name)` | `GET /v1/datasets/{name}/export` |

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
as live tiles by tilesets made in the dashboard; tiles follow every write. Every dataset call needs a secret key
(a publishable key gets 403 `secret_key_required`). Datasets are named in paths, like geofence tags.

```python
client.datasets.create(name="stores", geometry_type="Point", columns=[{"name": "status", "type": "text"}])
client.datasets.write_features(
    "stores",
    upsert=[{"id": "store-17", "geometry": {"type": "Point", "coordinates": [2.3522, 48.8566]},
             "properties": {"status": "open"}}],
)
for store in client.datasets.iter_features("stores", bbox=(2, 48, 3, 49)):
    print(store["id"])

job = client.datasets.import_file("stores", "shops.csv", id_property="name")  # a path, bytes or an open file
job = client.datasets.wait_for_import("stores", job)  # polls until "done" or "failed"
print(job["status"], job["result"] or job["message"])
```

`import_file` sends the file as the request body, with `filename` (default: the path's or open file's name) telling
the API what it is by its extension (`.geojson`, `.json`, `.csv`, `.gpkg`, `.zip`, `.kml`, `.kmz`, `.fgb`, `.gml`,
`.gpx`). Text you have in memory goes as bytes: `import_file("stores", csv.encode(), filename="shops.csv")`. Imports
and `export` wait at least 2 minutes per attempt (`timeout=` to change it). `wait_for_import` polls every 2 seconds
for up to 10 minutes (`interval=`, `timeout=`); it returns a failed import rather than raising, so check `status`.

`write_features` takes up to 1000 upserts and deletes together, in one transaction. Ids and names of `.` or `..`
are refused with `invalid_request` before anything is sent (URLs resolve them, escaped or not, so the request would
reach another endpoint); `delete_feature` deletes such an id in a batch instead. Everything else in a path is
percent-encoded.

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
| 400 | `invalid_input`, `bad_request` |
| 401 | `invalid_key` |
| 402 | `plan_limit` |
| 403 | `secret_key_required`, `origin_not_allowed` |
| 404 | `not_found` |
| 429 | `rate_limited` (with `retry_after`), `monthly_quota_exceeded` |
| 0 | `network_error`, `timeout` (no response arrived) |

## Retries and timeouts

The SDK retries up to 3 times, with exponential backoff and jitter, on:

- `429` with code `rate_limited` (waiting the `Retry-After` seconds the API sends),
- `502`, `503`, `504`,
- network errors and timeouts.

It never retries other 4xx responses or `monthly_quota_exceeded`. Calls that aren't safe to send twice are retried
only after `429 rate_limited`, which the API sends before doing anything: `fraud.attest()` (its nonce is single
use), `datasets.create()`, `datasets.add_column()` and `datasets.import_file()` (an append import sent twice would
load the file twice). After a timeout, network error or 5xx the first attempt may have worked, so those are raised. A `Retry-After` over 60 seconds is not waited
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
`STOPPED_TRIP`, `FAILED_FRAUD_CHECK`, `BLOCKED`). Events carry `type` as a plain string, so new types never break parsing; compare with `==`, or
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
