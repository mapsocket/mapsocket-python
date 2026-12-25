# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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
