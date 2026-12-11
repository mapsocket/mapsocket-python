from __future__ import annotations

import datetime as dt
import json
from typing import Any, Dict

import httpx
import pytest
import respx

import mapsocket
from mapsocket import NOT_GIVEN, MapSocket, MapSocketError

from .conftest import KEY


def body(route: respx.Route) -> Any:
    return json.loads(route.calls.last.request.content)


def test_sends_key_as_authorization_header(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/users").respond(200, json={"users": []})
    client.users.list()
    request = route.calls.last.request
    assert request.headers["authorization"] == KEY
    assert request.headers["user-agent"] == f"mapsocket-python/{mapsocket.__version__}"
    assert request.headers["accept"] == "application/json"


def test_key_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAPSOCKET_SECRET_KEY", "sk_live_from_env")
    with respx.mock(base_url="https://api.mapsocket.com/v1") as mock, MapSocket() as client:
        route = mock.get("/users").respond(200, json={"users": []})
        client.users.list()
    assert route.calls.last.request.headers["authorization"] == "sk_live_from_env"


def test_missing_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAPSOCKET_SECRET_KEY", raising=False)
    with pytest.raises(MapSocketError) as info:
        MapSocket()
    assert info.value.code == "missing_key"


@pytest.mark.parametrize(
    "base_url", ["http://localhost:8787", "http://localhost:8787/", "http://localhost:8787/v1"]
)
def test_custom_base_url(base_url: str) -> None:
    with respx.mock(base_url="http://localhost:8787/v1") as mock, MapSocket(KEY, base_url=base_url) as client:
        route = mock.get("/events").respond(200, json={"events": []})
        assert client.events.list() == []
    assert route.called


def test_timeout_is_configurable() -> None:
    with respx.mock(base_url="https://api.mapsocket.com/v1") as mock, MapSocket(KEY, timeout=2.5) as client:
        route = mock.get("/users").respond(200, json={"users": []})
        client.users.list()
    timeout = route.calls.last.request.extensions["timeout"]
    assert timeout["read"] == 2.5 and timeout["connect"] == 2.5


def test_default_timeout_is_ten_seconds(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/users").respond(200, json={"users": []})
    client.users.list()
    assert route.calls.last.request.extensions["timeout"]["read"] == 10.0


def test_track_sends_camel_case_json(client: MapSocket, mock: respx.MockRouter) -> None:
    result: Dict[str, Any] = {
        "user": {"userId": "u1"},
        "events": [],
        "geofences": [],
        "place": None,
        "country": None,
        "state": None,
    }
    route = mock.post("/track").respond(200, json=result)
    out = client.track(
        user_id="u1",
        latitude=38.7101,
        longitude=-9.1405,
        accuracy=12,
        device_type="iOS",
        device_os="17.4",
        stopped=True,
        metadata={"shift": "a"},
        beacons=[{"type": "ibeacon", "uuid": "f7826da6-4fa2-4e98-8024-bc5b71e0893e", "major": 1, "minor": 2}],
        recorded_at=dt.datetime(2026, 12, 1, 9, 30, tzinfo=dt.timezone.utc),
    )
    assert out == result
    request = route.calls.last.request
    assert request.headers["content-type"] == "application/json"
    assert body(route) == {
        "userId": "u1",
        "latitude": 38.7101,
        "longitude": -9.1405,
        "accuracy": 12,
        "deviceType": "iOS",
        "deviceOS": "17.4",
        "stopped": True,
        "metadata": {"shift": "a"},
        "beacons": [
            {"type": "ibeacon", "uuid": "f7826da6-4fa2-4e98-8024-bc5b71e0893e", "major": 1, "minor": 2}
        ],
        "recordedAt": "2026-12-01T09:30:00Z",
    }


def test_not_given_is_omitted_and_none_is_null(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.patch("/trips/order-1").respond(200, json={"trip": {"id": "t"}, "events": []})
    client.trips.update("order-1", status="started", scheduled_arrival_at=None, mode=NOT_GIVEN)
    assert body(route) == {"status": "started", "scheduledArrivalAt": None}


def test_context_query(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/context").respond(
        200, json={"geofences": [], "place": None, "country": None, "state": None}
    )
    client.context(38.7101, -9.1405)
    assert route.calls.last.request.url.params["coordinates"] == "38.7101,-9.1405"


def test_small_coordinates_never_use_exponent_notation(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/context").respond(200, json={})
    client.context(0.00001, -0.0)
    assert route.calls.last.request.url.params["coordinates"] == "0.00001,0"


def test_search_places_query(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get("/search/places").respond(200, json={"places": [{"id": "p1", "name": "Cafe"}]})
    places = client.search_places(
        38.71, -9.14, radius=500, limit=5, chains=["starbucks", "costa"], categories=["cafe"]
    )
    assert places == [{"id": "p1", "name": "Cafe"}]
    params = route.calls.last.request.url.params
    assert dict(params) == {
        "near": "38.71,-9.14",
        "radius": "500",
        "limit": "5",
        "chains": "starbucks,costa",
        "categories": "cafe",
    }


def test_elevation_query(client: MapSocket, mock: respx.MockRouter) -> None:
    payload = {"units": "ft", "elevations": [{"latitude": 46.85, "longitude": -121.76, "elevation": 14411.0}]}
    route = mock.get("/elevation").respond(200, json=payload)
    assert client.elevation([(46.85, -121.76), (47.0, -122.0)], units="ft") == payload
    params = route.calls.last.request.url.params
    assert params["locations"] == "46.85,-121.76|47,-122"
    assert params["units"] == "ft"


@pytest.mark.parametrize("count", [0, 101])
def test_elevation_point_limits(client: MapSocket, count: int) -> None:
    with pytest.raises(MapSocketError) as info:
        client.elevation([(1.0, 2.0)] * count)
    assert info.value.code == "invalid_request"


def test_path_segments_are_encoded(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get(url__regex=r".*/geofences/store%3Aeu/a%2Fb$").respond(
        200, json={"geofence": {"id": "g"}}
    )
    assert client.geofences.get("store:eu", "a/b") == {"id": "g"}
    assert route.called


def test_delete_returns_none_on_204(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.delete("/users/u1").respond(204)
    client.users.delete("u1")
    assert route.call_count == 1


def test_custom_http_client_is_used_and_not_closed() -> None:
    http = httpx.Client()
    with respx.mock(base_url="https://api.mapsocket.com/v1") as mock:
        mock.get("/users").respond(200, json={"users": []})
        with MapSocket(KEY, http_client=http) as client:
            client.users.list()
    assert not http.is_closed
    http.close()


def test_default_headers_are_sent() -> None:
    with respx.mock(base_url="https://api.mapsocket.com/v1") as mock:
        route = mock.get("/users").respond(200, json={"users": []})
        with MapSocket(KEY, default_headers={"X-Request-Source": "tests"}) as client:
            client.users.list()
    assert route.calls.last.request.headers["x-request-source"] == "tests"
