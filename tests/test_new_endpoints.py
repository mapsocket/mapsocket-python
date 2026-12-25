"""Elevation profiles, isochrone refreshes, trips with stops and the stop event types."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import httpx
import pytest
import respx

from mapsocket import AsyncMapSocket, ErrorCode, EventType, MapSocket, MapSocketError
from mapsocket.types import GeoEvent, trip_stop_data

RATE_LIMITED = {"error": {"code": "rate_limited", "message": "Too many requests for this key. Retry in 0s."}}
UNAVAILABLE = {"error": {"code": "unavailable", "message": "Try again"}}
PROFILE = {
    "units": "m",
    "length": 1523.4,
    "minElevation": 812.0,
    "maxElevation": 951.5,
    "ascent": 139.5,
    "descent": 0.0,
    "elevations": [
        {"latitude": 45.83, "longitude": 6.86, "distance": 0.0, "elevation": 812.0},
        {"latitude": 45.84, "longitude": 6.87, "distance": 1523.4, "elevation": None},
    ],
}
ISOCHRONE = {
    "id": "g1",
    "type": "isochrone",
    "tag": "store",
    "externalId": "lisbon/baixa",
    "minutes": 10,
    "mode": "car",
    "isochroneComputedAt": "2026-12-25T10:00:00.000Z",
}
STOP = {
    "index": 0,
    "externalId": "drop-1",
    "geofenceTag": None,
    "geofenceExternalId": None,
    "location": {"type": "Point", "coordinates": [-9.14, 38.71]},
    "radius": 50,
    "metadata": {"parcel": "P-1"},
    "status": "skipped",
    "approachingAt": None,
    "arrivedAt": None,
    "skippedAt": "2026-12-25T10:05:00.000Z",
    "eta": None,
}
TRIP = {"id": "t1", "externalId": "route-7", "status": "started", "stops": [STOP], "currentStopIndex": 1}


def body(route: respx.Route, index: int = -1) -> Any:
    return json.loads(route.calls[index].request.content)


# ---------------------------------------------------------------- elevation profiles


def test_elevation_profile_takes_lat_lng_pairs(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/elevation/profile").respond(200, json=PROFILE)
    assert client.elevation_profile(line=[(45.83, 6.86), (45.84, 6.87)], samples=50) == PROFILE
    assert body(route) == {
        "line": {"type": "LineString", "coordinates": [[6.86, 45.83], [6.87, 45.84]]},
        "samples": 50,
    }


def test_elevation_profile_takes_geojson_or_a_polyline(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/elevation/profile").respond(200, json={**PROFILE, "units": "ft"})
    line = {"type": "LineString", "coordinates": [[6.86, 45.83], [6.87, 45.84]]}
    client.elevation_profile(line=line, units="ft")
    assert body(route) == {"line": line, "units": "ft"}
    client.elevation_profile(polyline="_p~iF~ps|U_ulLnnqC", precision=6, spacing=250.5)
    assert body(route) == {"polyline": "_p~iF~ps|U_ulLnnqC", "precision": 6, "spacing": 250.5}


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"line": [(0, 0), (1, 1)], "polyline": "??"},
        {"polyline": "_p~iF~ps|U_ulLnnqC", "samples": 10, "spacing": 10},
    ],
)
def test_elevation_profile_refuses_ambiguous_input(
    client: MapSocket, mock: respx.MockRouter, kwargs: Dict[str, Any]
) -> None:
    route = mock.post("/elevation/profile").respond(200, json=PROFILE)
    with pytest.raises(MapSocketError) as info:
        client.elevation_profile(**kwargs)
    assert info.value.code == "invalid_request"
    assert not route.called


def test_elevation_profile_is_a_read_and_keeps_the_usual_retries(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/elevation/profile").mock(
        side_effect=[httpx.Response(503, json=UNAVAILABLE), httpx.Response(200, json=PROFILE)]
    )
    assert client.elevation_profile(polyline="_p~iF~ps|U_ulLnnqC")["length"] == 1523.4
    assert route.call_count == 2 and len(sleeps) == 1


# ---------------------------------------------------------------- isochrone refreshes


def test_refresh_one_isochrone(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/geofences/store/lisbon%2Fbaixa/refresh").respond(200, json={"geofence": ISOCHRONE})
    geofence = client.geofences.refresh("store", "lisbon/baixa")
    assert geofence["isochroneComputedAt"] == "2026-12-25T10:00:00.000Z"
    assert route.calls.last.request.url.raw_path == b"/v1/geofences/store/lisbon%2Fbaixa/refresh"


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (409, "not_isochrone"),
        (409, "geofence_changed"),
        (501, "routing_not_configured"),
    ],
)
def test_refresh_errors_carry_their_codes(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], status: int, code: str
) -> None:
    route = mock.post("/geofences/store/a/refresh").respond(
        status, json={"error": {"code": code, "message": "no"}}
    )
    with pytest.raises(MapSocketError) as info:
        client.geofences.refresh("store", "a")
    assert (info.value.status, info.value.code) == (status, code)
    assert isinstance(ErrorCode.parse(code), ErrorCode)
    assert route.call_count == 1 and sleeps == []


def test_refresh_retries_routing_failures_and_rate_limits_like_any_call(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    routing = {"error": {"code": "routing_unavailable", "message": "Try again shortly."}}
    route = mock.post("/geofences/store/a/refresh").mock(
        side_effect=[
            httpx.Response(502, json=routing),
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "1"}),
            httpx.Response(200, json={"geofence": ISOCHRONE}),
        ]
    )
    assert client.geofences.refresh("store", "a") == ISOCHRONE
    assert route.call_count == 3 and len(sleeps) == 2 and sleeps[1] >= 1

    # Past the project's 1,000 an hour: a Retry-After too long to wait out is raised with retry_after set.
    mock.post("/geofences/store/a/refresh").respond(429, json=RATE_LIMITED, headers={"Retry-After": "1800"})
    with pytest.raises(MapSocketError) as info:
        client.geofences.refresh("store", "a")
    assert info.value.code == ErrorCode.RATE_LIMITED and info.value.retry_after == 1800


def test_refresh_isochrones_body_and_result(client: MapSocket, mock: respx.MockRouter) -> None:
    result = {
        "refreshed": [
            {"id": "g1", "tag": "store", "externalId": "a", "isochroneComputedAt": "2026-12-25T10:00:00Z"}
        ],
        "failed": [
            {
                "id": "g2",
                "tag": "store",
                "externalId": "b",
                "error": {
                    "code": "routing_unavailable",
                    "message": "The routing engine couldn't compute it.",
                },
            }
        ],
        "next": "g2",
        "stopped": "time_limit",
    }
    route = mock.post("/geofences/refresh-isochrones").respond(200, json=result)
    assert client.geofences.refresh_isochrones() == result
    assert body(route) == {}
    client.geofences.refresh_isochrones(
        tag="store", after="g2", computed_before="2026-12-01T00:00:00Z", limit=10
    )
    assert body(route) == {
        "tag": "store",
        "after": "g2",
        "computedBefore": "2026-12-01T00:00:00Z",
        "limit": 10,
    }


def test_refresh_isochrones_is_retried_only_after_429(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    for status in (502, 503, 504):
        mock.reset()
        route = mock.post("/geofences/refresh-isochrones").respond(status, json=UNAVAILABLE)
        with pytest.raises(MapSocketError):
            client.geofences.refresh_isochrones()
        assert route.call_count == 1
    mock.post("/geofences/refresh-isochrones").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(MapSocketError) as info:
        client.geofences.refresh_isochrones()
    assert info.value.code == "timeout"
    mock.reset()
    running = mock.post("/geofences/refresh-isochrones").respond(
        409, json={"error": {"code": "refresh_running", "message": "Already running."}}
    )
    with pytest.raises(MapSocketError) as info:
        client.geofences.refresh_isochrones()
    assert info.value.code == ErrorCode.REFRESH_RUNNING and running.call_count == 1
    assert sleeps == []

    mock.reset()
    route = mock.post("/geofences/refresh-isochrones").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "0"}),
            httpx.Response(200, json={"refreshed": [], "failed": [], "next": None, "stopped": None}),
        ]
    )
    assert client.geofences.refresh_isochrones(tag="store")["next"] is None
    assert route.call_count == 2 and len(sleeps) == 1


# ---------------------------------------------------------------- trips with stops


def test_create_a_trip_with_stops(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/trips").respond(201, json={"trip": TRIP, "events": []})
    result = client.trips.create(
        external_id="route-7",
        user_id="courier-118",
        stops=[
            {"location": (38.71, -9.14), "radius": 50, "externalId": "drop-1", "metadata": {"parcel": "P-1"}},
            {"geofenceTag": "store", "geofenceExternalId": "baixa"},
            {"location": {"type": "Point", "coordinates": [-9.15, 38.72]}},
        ],
    )
    assert result["trip"]["currentStopIndex"] == 1
    assert result["trip"]["stops"][0]["status"] == "skipped"
    assert body(route) == {
        "externalId": "route-7",
        "userId": "courier-118",
        "stops": [
            {
                "location": {"type": "Point", "coordinates": [-9.14, 38.71]},
                "radius": 50,
                "externalId": "drop-1",
                "metadata": {"parcel": "P-1"},
            },
            {"geofenceTag": "store", "geofenceExternalId": "baixa"},
            {"location": {"type": "Point", "coordinates": [-9.15, 38.72]}},
        ],
    }


def test_skip_stop(client: MapSocket, mock: respx.MockRouter) -> None:
    event = {"id": "e1", "type": "user.updated_trip", "data": {"stopIndex": 0, "stopCount": 3, "stop": STOP}}
    route = mock.post("/trips/route%2F7/stops/0/skip").respond(200, json={"trip": TRIP, "events": [event]})
    result = client.trips.skip_stop("route/7", 0)
    data = trip_stop_data(result["events"][0])
    assert data is not None and data["stop"]["status"] == "skipped"
    assert route.calls.last.request.url.raw_path == b"/v1/trips/route%2F7/stops/0/skip"
    for bad in ("1", 1.0, True):
        with pytest.raises(MapSocketError) as info:
            client.trips.skip_stop("route-7", bad)  # type: ignore[arg-type]
        assert info.value.code == "invalid_request"


def test_skip_stop_is_retried_only_after_429(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/trips/r/stops/1/skip").respond(503, json=UNAVAILABLE)
    with pytest.raises(MapSocketError):
        client.trips.skip_stop("r", 1)
    assert route.call_count == 1 and sleeps == []
    mock.reset()
    changed = mock.post("/trips/r/stops/1/skip").respond(
        409, json={"error": {"code": "trip_changed", "message": "Load it and retry."}}
    )
    with pytest.raises(MapSocketError) as info:
        client.trips.skip_stop("r", 1)
    assert info.value.code == ErrorCode.TRIP_CHANGED and changed.call_count == 1


def test_stop_event_types_and_data() -> None:
    assert EventType.parse("user.approaching_trip_stop") is EventType.APPROACHING_TRIP_STOP
    assert EventType.parse("user.arrived_at_trip_stop") is EventType.ARRIVED_AT_TRIP_STOP
    arrived: GeoEvent = {
        "type": "user.arrived_at_trip_stop",
        "trip": {"id": "t1", "currentStopIndex": 1, "stopCount": 3},
        "data": {"stopIndex": 0, "stopCount": 3, "stop": STOP},
    }
    data = trip_stop_data(arrived)
    assert data is not None and data["stopIndex"] == 0 and data["stop"]["externalId"] == "drop-1"
    blocked: GeoEvent = {"type": "user.blocked", "data": {"source": "api", "blockedUntil": None}}
    assert trip_stop_data(blocked) is None
    assert trip_stop_data({"type": "user.entered_geofence", "data": None}) is None


# ---------------------------------------------------------------- async


@pytest.mark.anyio
async def test_async_new_endpoints(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    profile = mock.post("/elevation/profile").respond(200, json=PROFILE)
    mock.post("/geofences/store/a/refresh").respond(200, json={"geofence": ISOCHRONE})
    bulk = mock.post("/geofences/refresh-isochrones").respond(503, json=UNAVAILABLE)
    trip = mock.post("/trips").respond(201, json={"trip": TRIP, "events": []})
    mock.post("/trips/r/stops/2/skip").respond(200, json={"trip": TRIP, "events": []})

    assert await aclient.elevation_profile(line=[(45.83, 6.86), (45.84, 6.87)]) == PROFILE
    assert body(profile)["line"]["coordinates"] == [[6.86, 45.83], [6.87, 45.84]]
    assert await aclient.geofences.refresh("store", "a") == ISOCHRONE
    with pytest.raises(MapSocketError):
        await aclient.geofences.refresh_isochrones(limit=5)
    assert bulk.call_count == 1 and sleeps == []
    await aclient.trips.create(external_id="r", user_id="u", stops=[{"location": (1.0, 2.0)}])
    assert body(trip)["stops"] == [{"location": {"type": "Point", "coordinates": [2.0, 1.0]}}]
    assert (await aclient.trips.skip_stop("r", 2))["trip"] == TRIP
    with pytest.raises(MapSocketError):
        await aclient.elevation_profile()
