from __future__ import annotations

import json
from typing import List

import httpx
import pytest
import respx

from mapsocket import AsyncMapSocket, MapSocketError

from .conftest import KEY

pytestmark = pytest.mark.anyio


async def test_async_track(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/track").respond(200, json={"user": {"userId": "u1"}, "events": []})
    result = await aclient.track(user_id="u1", latitude=38.7, longitude=-9.1, foreground=True)
    assert result["user"]["userId"] == "u1"
    request = route.calls.last.request
    assert request.headers["authorization"] == KEY
    assert json.loads(request.content) == {
        "userId": "u1",
        "latitude": 38.7,
        "longitude": -9.1,
        "foreground": True,
    }


async def test_async_resources(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    mock.get("/geofences").respond(200, json={"geofences": [{"id": "g1"}]})
    mock.post("/trips").respond(201, json={"trip": {"id": "t1"}, "events": []})
    mock.post("/events/e1/verification").respond(
        200, json={"event": {"id": "e1", "verification": "accepted"}}
    )
    deleted = mock.delete("/beacons/door/b1").respond(204)
    assert await aclient.geofences.list(tag="store") == [{"id": "g1"}]
    assert (await aclient.trips.create(external_id="o1", user_id="u1"))["trip"]["id"] == "t1"
    assert (await aclient.events.verify("e1", "accepted"))["verification"] == "accepted"
    await aclient.beacons.delete("door", "b1")
    assert deleted.call_count == 1


async def test_async_retries_429(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    rate_limited = {"error": {"code": "rate_limited", "message": "slow down"}}
    route = mock.get("/users").mock(
        side_effect=[
            httpx.Response(429, json=rate_limited, headers={"Retry-After": "1"}),
            httpx.Response(200, json={"users": []}),
        ]
    )
    assert await aclient.users.list() == []
    assert route.call_count == 2
    assert len(sleeps) == 1 and 1.0 <= sleeps[0] <= 1.25


async def test_async_error_mapping(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    mock.get("/trips/t1").respond(403, json={"error": {"code": "secret_key_required", "message": "Needs sk"}})
    with pytest.raises(MapSocketError) as info:
        await aclient.trips.get("t1")
    assert (info.value.status, info.value.code) == (403, "secret_key_required")
    assert sleeps == []


async def test_async_network_error(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    mock.get("/users").mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(MapSocketError) as info:
        await aclient.users.list()
    assert info.value.code == "network_error"
    assert len(sleeps) == 3


async def test_async_context_manager(mock: respx.MockRouter) -> None:
    mock.get("/elevation").respond(200, json={"units": "m", "elevations": []})
    async with AsyncMapSocket(KEY) as client:
        assert (await client.elevation([(1.0, 2.0)]))["units"] == "m"
    assert client._transport.http.is_closed


async def test_async_fraud(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    check = mock.post("/fraud/check").respond(
        200, json={"fraud": {"passed": True, "score": 0}, "country": None}
    )
    mock.get("/fraud/users/u1").respond(200, json={"userId": "u1", "fraud": {"passed": True}, "signals": []})
    mock.get("/fraud/signals").respond(200, json={"signals": [{"id": "s1"}]})
    result = await aclient.fraud.check(user_id="u1", latitude=1, longitude=2, webdriver=True)
    assert result["fraud"]["score"] == 0
    assert json.loads(check.calls.last.request.content) == {
        "userId": "u1",
        "latitude": 1,
        "longitude": 2,
        "webdriver": True,
    }
    assert (await aclient.fraud.get_user("u1"))["userId"] == "u1"
    assert await aclient.fraud.list_signals(user_id="u1") == [{"id": "s1"}]

    challenge = mock.post("/fraud/challenge").respond(
        200, json={"nonce": "n", "expiresAt": "2026-12-25T10:05:00Z"}
    )
    attest = mock.post("/fraud/attest").respond(
        200, json={"verdict": "passed", "expiresAt": "2026-12-26T10:00:00Z"}
    )
    assert (await aclient.fraud.challenge(platform="ios", user_id="u1", device_id="d1"))["nonce"] == "n"
    assert json.loads(challenge.calls.last.request.content) == {
        "platform": "ios",
        "userId": "u1",
        "deviceId": "d1",
    }
    attested = await aclient.fraud.attest(
        platform="ios", user_id="u1", device_id="d1", nonce="n", key_id="k", assertion="a"
    )
    assert attested["verdict"] == "passed"
    assert json.loads(attest.calls.last.request.content) == {
        "platform": "ios",
        "userId": "u1",
        "deviceId": "d1",
        "nonce": "n",
        "keyId": "k",
        "assertion": "a",
    }
    track = mock.post("/track").respond(200, json={"user": {"userId": "u1"}, "events": []})
    await aclient.track(user_id="u1", latitude=1, longitude=2, time_zone="Europe/Lisbon")
    assert json.loads(track.calls.last.request.content)["timeZone"] == "Europe/Lisbon"
