# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.7.0] - 2026-12-30

### Added

- Pre-built tiles for tilesets: `tilesets.update(name, tiles="built" | "on_demand")` turns them on and off;
  `tilesets.build(name)` (`POST /v1/tilesets/{name}/build`: the build queued, or the open one),
  `tilesets.list_builds(name)` (`GET …/builds`, the last 20, newest first) and `tilesets.cancel_build(name, build_id)`
  (`DELETE …/builds/{build_id}`), sync and async. `Tileset` has `tilesMode`, `build`, `builtAt` and `builtBytes`.
  Types `TileBuild`, `TileBuildReason`, `TileBuildStatus` and `TilesMode`; error codes `NOT_BUILT`, `NOT_RUNNING`,
  `BUILD_BACKOFF` and `TILE_BUILDS_OFF`. `build` is retried only after 429 `rate_limited` (a build queued by a
  first attempt may end before a retry, which would then start another); 429 `build_backoff` is never retried.

## [0.6.0] - 2026-12-27

### Added

- Dataset `tiles`: `datasets.create(tiles=True)` and `datasets.update(name, tiles=True/False)` turn a dataset's own
  live vector tiles on or off (off by default; once on, any key of the project reads every column through them).
  `Dataset` gains `tiles`, `featuresUrl`, `tilesStatus` (`off`, `live` or `quarantined`), `tilesStatusReason`,
  `tilesQuarantinedUntil`, and `tileJsonUrl`, `tileUrl` and `eventsUrl` (`None` while tiles are off).
- Feature queries: `datasets.list_features` and `iter_features` take `filter` (one `column:op:value` string or a list,
  up to 10, sent as repeated `filter` parameters) and `properties` (only those columns; `[]` for none), and
  `list_features` takes `count=True` (adds `count` and `countCapped`; `limit=0` returns the count alone).
  `datasets.export` takes `bbox`, `filter` and `properties` too.
- `datasets.patch_feature(name, id, properties=, geometry=)`: `PATCH /v1/datasets/{name}/features/{id}`, which sets
  the properties it names (`None` clears one), keeps the rest, and replaces the geometry if given.
- `datasets.write_features(patch=[...])`: patches alongside upserts and deletes in one batch. Type `FeaturePatch`.
- `Tileset["tilesStatus"]` (`live`, `quarantined` or `None`), `tilesStatusReason` and `tilesQuarantinedUntil`.
- `TrackedUser["recordedAt"]`: when the stored location was recorded (`lastSeenAt` is when the API heard from the
  user).
- `ErrorCode` members `HOSTED_DATASETS_UNAVAILABLE`, `DATASET_EXISTS`, `INVALID_DATASET`, `INVALID_FEATURE`,
  `INVALID_FILTER`, `INVALID_PROPERTIES`, `FILTER_TOO_BROAD` and `READS_BUSY` (503, retried).

## [0.5.0] - 2026-12-26

### Added

- `client.datasets` (and the async client's) for hosted datasets, secret key: `list`, `create`, `get`, `update`
  (rename or describe) and `delete` datasets; `add_column` and `drop_column`; `list_features` (one page, with `bbox`,
  `limit` and `cursor`) and `iter_features` (every page); `get_feature`, `put_feature` and `delete_feature` by your
  own id; `write_features` (up to 1000 upserts and deletes in one transaction); `import_file` (a path, bytes or an
  open file, sent as the body), `get_import`, `list_imports` and `wait_for_import` (polls until done or failed); and
  `export` as one GeoJSON FeatureCollection. `create`, `add_column` and `import_file` are retried only after 429
  `rate_limited`; imports and exports wait at least 2 minutes per attempt. Ids and names of `.` or `..` are refused
  in paths, and `delete_feature` deletes such an id in a batch.
- Types `Dataset`, `DatasetColumn`, `DatasetImport`, `DatasetImportResult`, `Feature`, `FeatureInput`,
  `FeaturePage`, `FeatureCollection`, `WriteFeaturesResult`, `FeatureId`, `BBox` and the dataset literals.
- `EventType.UNBLOCKED` (`user.unblocked`: a block lifted through the API or dashboard, or a timed block that ran
  out) and `GeoEvent["data"]`: for `user.blocked` and `user.unblocked`, `source` (`rule`, `api`, `dashboard` or
  `expired`), `blockedUntil` and, for rule blocks, `rule`. `user.blocked` now also comes from API and dashboard blocks.
- `client.tilesets` (and the async client's) for tilesets over hosted datasets, secret key: `list`, `create` (returns
  `{"tileset", "deployError"?}`: the tileset is kept when its worker can't start), `get`, `update` (`None` clears
  `attribution` or `description`), `delete` and `deploy`. `create` is retried only after 429 `rate_limited`.
- `client.georef` for georeferenced image maps, secret key: `list`, `upload` (a path, bytes or a binary file, sent as
  multipart/form-data; read into memory so a 429 can be retried, at most 200 MB), `get`, `update` (control points,
  transform, resampling, crop; `crop_pixels=None` clears it), `publish` (202), `wait_for_publish` (polls until the map
  isn't `processing`), `delete`, and the binary `image` (the preview) and `download` (the warped GeoTIFF), returned as
  bytes or streamed to a path or file with `to=`. `upload` and `publish` are retried only after 429 `rate_limited`;
  downloads only before their body starts.
- `client.elevation_profile(line=, polyline=, precision=, samples=, spacing=, units=)`: `POST /v1/elevation/profile`,
  a line as `(latitude, longitude)` pairs, a GeoJSON LineString or an encoded polyline.
- `client.geofences.refresh(tag, external_id)` and `refresh_isochrones(tag=, after=, computed_before=, limit=)`
  (`refreshed`, `failed`, `next`, `stopped`). Both are retried only after 429 `rate_limited`, since every attempt
  is charged, and wait at least 30 and 60 seconds per attempt (`timeout=`). `Geofence["isochroneComputedAt"]`.
- `ErrorCode.TASK_TAKEN` (`task_taken`, 409): another active trip, or another geofence, already has the project +
  task pair.
- Docs and tests for trips' `external_project_id` / `external_task_id` (on `trips.create`, `Trip`, the trip in trip
  events, and the `trips.list` filters), for geofences' (on `geofences.create` / `upsert`, `Geofence`, and the
  `geofences.list` filters), and for `events.list(trip_id=, external_project_id=, external_task_id=)`, which the
  client already sent. On `trips.create` they're secret key only: a publishable key gets 403 `secret_key_required`.
- `GeofenceRef.externalProjectId` / `externalTaskId`: there when the geofence has them, including in
  `geofences.check_point`'s `GeofenceCheckResult.geofence`.
- `client.trips.create(stops=[...])` for trips with stops (secret key), `Trip["stops"]` and `Trip["currentStopIndex"]`,
  and `client.trips.skip_stop(id, index)` (retried only after 429 `rate_limited`).
- `EventType.APPROACHING_TRIP_STOP` and `ARRIVED_AT_TRIP_STOP` (`user.approaching_trip_stop`,
  `user.arrived_at_trip_stop`), `TripStopEventData`, `BlockEventData` and `mapsocket.types.trip_stop_data(event)`.
- `mapsocket.ErrorCode`: the known error codes, including the new `conflict`, `worker_unavailable`,
  `dashboard_only`, `invalid_tileset`, `not_published`, `payload_too_large`, `busy`, `not_isochrone`,
  `geofence_changed`, `refresh_running`, `routing_unavailable`, `routing_not_configured` and `trip_changed`.
- Types `Tileset`, `TilesetLayer`, `TilesetCreateResult`, `HostedLayerInput`, `GeorefMap`, `GeorefGcp`, `GeorefFit`,
  `GcpResidual`, `ElevationProfile`, `ElevationProfilePoint`, `RefreshIsochronesResult`, `RefreshedIsochrone`,
  `FailedIsochrone`, `ApiErrorBody`, `TripStop`, `TripStopInput` and their literals.

### Changed

- 503 `worker_unavailable` is never retried: the API answers it after saving the change.
- README: the hosted datasets example is formatted as `ruff format` wants it.

## [0.4.0] - 2026-12-25

### Added

- `fraud.challenge(platform=, user_id=, device_id=)` (`POST /v1/fraud/challenge`) and `fraud.attest(...)`
  (`POST /v1/fraud/attest`): relay device attestation (Play Integrity, App Attest) for your own app through your
  server, with either key. The mobile SDKs normally do this themselves. New types `FraudChallenge`,
  `FraudAttestResult` and `FraudPlatform`.
- `FraudInfo["device"]` and `FraudCheck["device"]` (type `FraudDevice`): the device's platform, attestation verdict,
  `attestedAt` and `expiresAt`, or `None`.
- `track()` and `fraud.check()` argument `time_zone`: the device's IANA time zone.
- `FraudSignalCode` gains `INTEGRITY_FAILED`, `ATTESTATION_FAILED`, `NO_ATTESTATION` and `TIMEZONE_MISMATCH`.

### Fixed

- README: the note on `ip` no longer splits the endpoint table.

## [0.3.0] - 2026-12-24

### Added

- `FraudInfo["network"]` and `FraudCheck["network"]` (type `FraudNetwork`): the IP's country, ASN, AS organisation
  and network kinds, or `None` when the network signals didn't run. The address itself is never returned.
- `track()` and `fraud.check()` argument `ip`: the end user's IP for the network fraud signals, sent from your server.
- `FraudSignalCode` gains the network codes `IP_TOR`, `IP_DATACENTER`, `IP_VPN`, `IP_PROXY`, `IP_COUNTRY_MISMATCH` and
  `IP_FAR`.

## [0.2.0] - 2026-12-24

### Added

- `fraud.check()` (`POST /v1/fraud/check`, paid plans): score a fix the way `track` would, without storing it.
  Takes the same arguments as `track()` with `user_id` optional; returns `{"fraud": {...}, "country": ...}` with the
  score, level, signals, `wouldSuppressEvents` and `wouldBlock`.
- `fraud.get_user(user_id)` (`GET /v1/fraud/users/{userId}`): a user's fraud state and latest signals.
- `fraud.list_signals(user_id=, code=, since=, before=, limit=)` (`GET /v1/fraud/signals`): signal history,
  newest first.
- `track()` arguments `speed` (m/s), `course` (degrees), `emulator`, `rooted` and `webdriver`.
- `FraudInfo` gains `score`, `level`, `signals` and `blockDescription`. New types `FraudSignal`,
  `FraudSignalRecord`, `FraudCheck`, `FraudCheckResult` and `FraudUserResult`, and `FraudLevel` and
  `FraudSignalCode` enums that tolerate unknown values (`parse`).
- `EventType.FAILED_FRAUD_CHECK` (`user.failed_fraud_check`) and `EventType.BLOCKED` (`user.blocked`).

### Fixed

- A path segment of `.` or `..` (a geofence tag, a user id...) is refused with `invalid_request` before any request
  is sent. URLs resolve these, escaped or not, so the request could reach a different endpoint.

## [0.1.0] - 2026-12-11

### Added

- `MapSocket` (sync) and `AsyncMapSocket` (async) clients on httpx, configured with `secret_key`, `base_url`,
  `timeout` (default 10 s), `max_retries` (default 3), `http_client` and `default_headers`.
- `track()`, `context()`, `search_places()` and `elevation()`.
- Resources: `geofences` (list, create, get, upsert, delete, import_geojson, import_csv, search, check,
  check_point, list_users), `trips`, `events` (including `verify`), `users` (including `search`), `beacons`,
  `places` and `fraud` (block, unblock).
- Typed responses (`TypedDict`s in `mapsocket.types`) and a `py.typed` marker.
- `EventType` enum that tolerates unknown event types.
- `MapSocketError(status, code, message, retry_after)` for every failure.
- Automatic retries with exponential backoff and jitter on 429 `rate_limited` (honouring `Retry-After`),
  502/503/504 and network errors.
- `mapsocket.webhooks.verify_webhook()` with constant-time HMAC-SHA256 comparison and timestamp tolerance.
