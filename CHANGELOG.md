# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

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
