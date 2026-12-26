from __future__ import annotations

import json
from typing import List

import httpx
import pytest
import respx

from mapsocket import AsyncMapSocket, ErrorCode, MapSocketError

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


async def test_async_trip_task_ids(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    trip = {
        "id": "t1",
        "externalId": "order-1041",
        "externalProjectId": "proj-17",
        "externalTaskId": "task-204",
    }
    created = mock.post("/trips").respond(201, json={"trip": trip, "events": []})
    listed = mock.get("/trips").respond(200, json={"trips": [trip]})
    events = mock.get("/events").respond(200, json={"events": []})
    result = await aclient.trips.create(
        external_id="order-1041",
        user_id="driver-118",
        external_project_id="proj-17",
        external_task_id="task-204",
    )
    assert result["trip"]["externalTaskId"] == "task-204"
    assert json.loads(created.calls.last.request.content) == {
        "externalId": "order-1041",
        "userId": "driver-118",
        "externalProjectId": "proj-17",
        "externalTaskId": "task-204",
    }
    assert await aclient.trips.list(external_project_id="proj-17", external_task_id="task-204") == [trip]
    assert dict(listed.calls.last.request.url.params) == {
        "externalProjectId": "proj-17",
        "externalTaskId": "task-204",
    }
    assert (
        await aclient.events.list(trip_id="t1", external_project_id="proj-17", external_task_id="task-204")
        == []
    )
    assert dict(events.calls.last.request.url.params) == {
        "tripId": "t1",
        "externalProjectId": "proj-17",
        "externalTaskId": "task-204",
    }


async def test_async_task_taken(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    mock.post("/trips").respond(
        409, json={"error": {"code": "task_taken", "message": 'Project "proj-17" task "task-204" is taken.'}}
    )
    with pytest.raises(MapSocketError) as info:
        await aclient.trips.create(
            external_id="o2", user_id="u2", external_project_id="proj-17", external_task_id="task-204"
        )
    assert info.value.status == 409
    assert info.value.code == ErrorCode.TASK_TAKEN


async def test_async_geofence_task_ids(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    zone = {
        "id": "g1",
        "tag": "zone",
        "externalId": "z1",
        "externalProjectId": "proj-17",
        "externalTaskId": "task-204",
    }
    put = mock.put("/geofences/zone/z1").respond(200, json={"geofence": zone})
    listed = mock.get("/geofences").respond(200, json={"geofences": [zone]})
    taken = mock.post("/geofences").respond(
        409,
        json={"error": {"code": "task_taken", "message": "That project and task already have a geofence."}},
    )
    result = await aclient.geofences.upsert(
        "zone",
        "z1",
        type="circle",
        center=(38.71, -9.14),
        radius=100,
        external_project_id="proj-17",
        external_task_id="task-204",
    )
    assert result["externalTaskId"] == "task-204"
    body = json.loads(put.calls.last.request.content)
    assert (body["externalProjectId"], body["externalTaskId"]) == ("proj-17", "task-204")
    assert await aclient.geofences.list(external_project_id="proj-17", external_task_id="task-204") == [zone]
    assert dict(listed.calls.last.request.url.params) == {
        "externalProjectId": "proj-17",
        "externalTaskId": "task-204",
    }
    with pytest.raises(MapSocketError) as info:
        await aclient.geofences.create(
            tag="zone",
            external_id="z2",
            type="circle",
            center=(38.71, -9.14),
            radius=100,
            external_project_id="proj-17",
            external_task_id="task-204",
        )
    assert taken.call_count == 1
    assert info.value.code == ErrorCode.TASK_TAKEN


async def test_async_trip_task_ids_need_a_secret_key(mock: respx.MockRouter) -> None:
    mock.post("/trips").respond(
        403,
        json={"error": {"code": "secret_key_required", "message": "Project and task ids need a secret key."}},
    )
    async with AsyncMapSocket("pk_live_example", max_retries=0) as pk:
        with pytest.raises(MapSocketError) as info:
            await pk.trips.create(
                external_id="o1", user_id="u1", external_project_id="proj-17", external_task_id="task-204"
            )
    assert info.value.status == 403
    assert info.value.code == ErrorCode.SECRET_KEY_REQUIRED


async def test_async_check_point_task_ids(aclient: AsyncMapSocket, mock: respx.MockRouter) -> None:
    ref = {
        "id": "g1",
        "tag": "zone",
        "externalId": "z1",
        "externalProjectId": "proj-17",
        "externalTaskId": "task-204",
        "description": "",
    }
    mock.get("/geofences/zone/z1/check").respond(200, json={"inside": True, "distance": 0, "geofence": ref})
    result = await aclient.geofences.check_point("zone", "z1", 41.4, 2.1)
    assert result["geofence"]["externalProjectId"] == "proj-17"
    assert result["geofence"]["externalTaskId"] == "task-204"
