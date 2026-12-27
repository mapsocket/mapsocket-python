"""Every endpoint: the SDK call hits the right method and path, sends the right body/query, unwraps the response."""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, Optional

import pytest
import respx

from mapsocket import EventType, FraudLevel, FraudSignalCode, MapSocket, MapSocketError
from mapsocket.types import TrackedUser

Call = Callable[[MapSocket], Any]

NONCE = "n" * 43
DEVICE = {"platform": "android", "verdict": "failed", "attestedAt": "2026-12-25T09:00:00Z", "expiresAt": None}

CASES: list[tuple[str, Call, str, str, Dict[str, Any], Any, Optional[Any], Optional[Dict[str, str]]]] = [
    # (id, call, method, path, response json, expected return, expected body, expected query)
    (
        "geofences.list",
        lambda c: c.geofences.list(tag="store", metadata={"region": "north"}, limit=50),
        "GET",
        "/geofences",
        {"geofences": [{"id": "g1"}]},
        [{"id": "g1"}],
        None,
        {"tag": "store", "limit": "50", "metadata[region]": "north"},
    ),
    (
        "geofences.create circle",
        lambda c: c.geofences.create(
            tag="store",
            external_id="lisbon-1",
            type="circle",
            center=(38.7101, -9.1405),
            radius=150,
            description="Lisbon",
            metadata={"region": "south"},
            dwell_threshold_minutes=None,
        ),
        "POST",
        "/geofences",
        {"geofence": {"id": "g1"}},
        {"id": "g1"},
        {
            "tag": "store",
            "externalId": "lisbon-1",
            "type": "circle",
            "radius": 150,
            "description": "Lisbon",
            "metadata": {"region": "south"},
            "dwellThresholdMinutes": None,
            "center": {"type": "Point", "coordinates": [-9.1405, 38.7101]},
        },
        None,
    ),
    (
        "geofences.get",
        lambda c: c.geofences.get("store", "lisbon-1"),
        "GET",
        "/geofences/store/lisbon-1",
        {"geofence": {"id": "g1"}},
        {"id": "g1"},
        None,
        None,
    ),
    (
        "geofences.upsert polygon",
        lambda c: c.geofences.upsert(
            "zone",
            "z1",
            type="polygon",
            geometry={"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
        ),
        "PUT",
        "/geofences/zone/z1",
        {"geofence": {"id": "g2"}},
        {"id": "g2"},
        {
            "type": "polygon",
            "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
        },
        None,
    ),
    (
        "geofences.upsert with task ids",
        lambda c: c.geofences.upsert(
            "zone",
            "z1",
            type="circle",
            center=(38.7101, -9.1405),
            radius=150,
            external_project_id="proj-17",
            external_task_id="task-204",
        ),
        "PUT",
        "/geofences/zone/z1",
        {"geofence": {"id": "g2", "externalProjectId": "proj-17", "externalTaskId": "task-204"}},
        {"id": "g2", "externalProjectId": "proj-17", "externalTaskId": "task-204"},
        {
            "type": "circle",
            "radius": 150,
            "externalProjectId": "proj-17",
            "externalTaskId": "task-204",
            "center": {"type": "Point", "coordinates": [-9.1405, 38.7101]},
        },
        None,
    ),
    (
        "geofences.create with task ids None",
        lambda c: c.geofences.create(
            tag="zone",
            external_id="z2",
            type="circle",
            center=(38.7101, -9.1405),
            radius=150,
            external_project_id=None,
            external_task_id=None,
        ),
        "POST",
        "/geofences",
        {"geofence": {"id": "g3", "externalProjectId": None, "externalTaskId": None}},
        {"id": "g3", "externalProjectId": None, "externalTaskId": None},
        {
            "tag": "zone",
            "externalId": "z2",
            "type": "circle",
            "radius": 150,
            "externalProjectId": None,
            "externalTaskId": None,
            "center": {"type": "Point", "coordinates": [-9.1405, 38.7101]},
        },
        None,
    ),
    (
        "geofences.list by task",
        lambda c: c.geofences.list(external_project_id="proj-17", external_task_id="task-204"),
        "GET",
        "/geofences",
        {"geofences": [{"id": "g2", "externalProjectId": "proj-17", "externalTaskId": "task-204"}]},
        [{"id": "g2", "externalProjectId": "proj-17", "externalTaskId": "task-204"}],
        None,
        {"externalProjectId": "proj-17", "externalTaskId": "task-204"},
    ),
    (
        "geofences.check_point with task ids",
        lambda c: c.geofences.check_point("zone", "z1", 41.4, 2.1),
        "GET",
        "/geofences/zone/z1/check",
        {
            "inside": True,
            "distance": 0,
            "geofence": {
                "id": "g1",
                "tag": "zone",
                "externalId": "z1",
                "externalProjectId": "proj-17",
                "externalTaskId": "task-204",
                "description": "",
            },
        },
        {
            "inside": True,
            "distance": 0,
            "geofence": {
                "id": "g1",
                "tag": "zone",
                "externalId": "z1",
                "externalProjectId": "proj-17",
                "externalTaskId": "task-204",
                "description": "",
            },
        },
        None,
        {"coordinates": "41.4,2.1"},
    ),
    (
        "geofences.check_point without task ids",
        lambda c: c.geofences.check_point("zone", "z2", 41.4, 2.1),
        "GET",
        "/geofences/zone/z2/check",
        {
            "inside": False,
            "distance": 212.4,
            "geofence": {"id": "g2", "tag": "zone", "externalId": "z2", "description": ""},
        },
        {
            "inside": False,
            "distance": 212.4,
            "geofence": {"id": "g2", "tag": "zone", "externalId": "z2", "description": ""},
        },
        None,
        {"coordinates": "41.4,2.1"},
    ),
    (
        "geofences.delete",
        lambda c: c.geofences.delete("store", "lisbon-1"),
        "DELETE",
        "/geofences/store/lisbon-1",
        {},
        None,
        None,
        None,
    ),
    (
        "geofences.import_geojson",
        lambda c: c.geofences.import_geojson({"type": "FeatureCollection", "features": []}, tag="zone"),
        "POST",
        "/geofences/import",
        {"imported": 0, "created": 0, "updated": 0},
        {"imported": 0, "created": 0, "updated": 0},
        {"featureCollection": {"type": "FeatureCollection", "features": []}, "tag": "zone"},
        None,
    ),
    (
        "geofences.search",
        lambda c: c.geofences.search(38.7, -9.1, radius=2000, tags=["store", "depot"], limit=10),
        "GET",
        "/search/geofences",
        {"geofences": [{"id": "g1", "distance": 12}]},
        [{"id": "g1", "distance": 12}],
        None,
        {"near": "38.7,-9.1", "radius": "2000", "tags": "store,depot", "limit": "10"},
    ),
    (
        "geofences.check",
        lambda c: c.geofences.check([(38.7, -9.1), {"id": "p2", "latitude": 1, "longitude": 2}], tag="store"),
        "POST",
        "/geofences/check",
        {"results": [{"inside": True}]},
        [{"inside": True}],
        {
            "points": [{"latitude": 38.7, "longitude": -9.1}, {"id": "p2", "latitude": 1, "longitude": 2}],
            "tag": "store",
        },
        None,
    ),
    (
        "geofences.check_point",
        lambda c: c.geofences.check_point("store", "lisbon-1", 38.7, -9.1),
        "GET",
        "/geofences/store/lisbon-1/check",
        {"inside": False, "distance": 40},
        {"inside": False, "distance": 40},
        None,
        {"coordinates": "38.7,-9.1"},
    ),
    (
        "geofences.list_users",
        lambda c: c.geofences.list_users("store", "lisbon-1", limit=5),
        "GET",
        "/geofences/store/lisbon-1/users",
        {"users": [{"userId": "u1"}]},
        [{"userId": "u1"}],
        None,
        {"limit": "5"},
    ),
    (
        "trips.list",
        lambda c: c.trips.list(status=["started", "approaching"], user_id="u1", delayed=True),
        "GET",
        "/trips",
        {"trips": []},
        [],
        None,
        {"status": "started,approaching", "userId": "u1", "delayed": "true"},
    ),
    (
        "trips.create",
        lambda c: c.trips.create(
            external_id="order-1",
            user_id="u1",
            mode="car",
            destination_geofence_tag="store",
            destination_geofence_external_id="lisbon-1",
            approaching_threshold=5,
        ),
        "POST",
        "/trips",
        {"trip": {"id": "t1"}, "events": []},
        {"trip": {"id": "t1"}, "events": []},
        {
            "externalId": "order-1",
            "userId": "u1",
            "mode": "car",
            "destinationGeofenceTag": "store",
            "destinationGeofenceExternalId": "lisbon-1",
            "approachingThreshold": 5,
        },
        None,
    ),
    (
        "trips.get",
        lambda c: c.trips.get("order-1"),
        "GET",
        "/trips/order-1",
        {"trip": {"id": "t1"}},
        {"id": "t1"},
        None,
        None,
    ),
    (
        "trips.update",
        lambda c: c.trips.update("order-1", status="completed"),
        "PATCH",
        "/trips/order-1",
        {"trip": {"id": "t1"}, "events": []},
        {"trip": {"id": "t1"}, "events": []},
        {"status": "completed"},
        None,
    ),
    ("trips.delete", lambda c: c.trips.delete("order-1"), "DELETE", "/trips/order-1", {}, None, None, None),
    (
        "trips.create with task ids",
        lambda c: c.trips.create(
            external_id="order-1041",
            user_id="driver-118",
            external_project_id="proj-17",
            external_task_id="task-204",
        ),
        "POST",
        "/trips",
        {
            "trip": {"id": "t1", "externalProjectId": "proj-17", "externalTaskId": "task-204"},
            "events": [
                {
                    "id": "e1",
                    "trip": {"id": "t1", "externalProjectId": "proj-17", "externalTaskId": "task-204"},
                }
            ],
        },
        {
            "trip": {"id": "t1", "externalProjectId": "proj-17", "externalTaskId": "task-204"},
            "events": [
                {
                    "id": "e1",
                    "trip": {"id": "t1", "externalProjectId": "proj-17", "externalTaskId": "task-204"},
                }
            ],
        },
        {
            "externalId": "order-1041",
            "userId": "driver-118",
            "externalProjectId": "proj-17",
            "externalTaskId": "task-204",
        },
        None,
    ),
    (
        "trips.create with task ids None",
        lambda c: c.trips.create(
            external_id="o1", user_id="u1", external_project_id=None, external_task_id=None
        ),
        "POST",
        "/trips",
        {"trip": {"id": "t1", "externalProjectId": None, "externalTaskId": None}, "events": []},
        {"trip": {"id": "t1", "externalProjectId": None, "externalTaskId": None}, "events": []},
        {"externalId": "o1", "userId": "u1", "externalProjectId": None, "externalTaskId": None},
        None,
    ),
    (
        "trips.list by task",
        lambda c: c.trips.list(external_project_id="proj-17", external_task_id="task-204"),
        "GET",
        "/trips",
        {"trips": [{"id": "t1", "externalProjectId": "proj-17", "externalTaskId": "task-204"}]},
        [{"id": "t1", "externalProjectId": "proj-17", "externalTaskId": "task-204"}],
        None,
        {"externalProjectId": "proj-17", "externalTaskId": "task-204"},
    ),
    (
        "events.list by trip and task",
        lambda c: c.events.list(
            trip_id="6f1c2a4e-0000-4000-8000-000000000001",
            external_project_id="proj 17",
            external_task_id="task-204",
        ),
        "GET",
        "/events",
        {"events": [{"id": "e1"}]},
        [{"id": "e1"}],
        None,
        {
            "tripId": "6f1c2a4e-0000-4000-8000-000000000001",
            "externalProjectId": "proj 17",
            "externalTaskId": "task-204",
        },
    ),
    (
        "events.list",
        lambda c: c.events.list(types=[EventType.ENTERED_GEOFENCE, "user.exited_geofence"], user_id="u1"),
        "GET",
        "/events",
        {"events": [{"id": "e1"}]},
        [{"id": "e1"}],
        None,
        {"types": "user.entered_geofence,user.exited_geofence", "userId": "u1"},
    ),
    (
        "events.list single type",
        lambda c: c.events.list(types=EventType.STARTED_TRIP, created_before="2026-12-01T00:00:00Z"),
        "GET",
        "/events",
        {"events": []},
        [],
        None,
        {"types": "user.started_trip", "createdBefore": "2026-12-01T00:00:00Z"},
    ),
    (
        "events.get",
        lambda c: c.events.get("e1"),
        "GET",
        "/events/e1",
        {"event": {"id": "e1"}},
        {"id": "e1"},
        None,
        None,
    ),
    ("events.delete", lambda c: c.events.delete("e1"), "DELETE", "/events/e1", {}, None, None, None),
    (
        "events.verify",
        lambda c: c.events.verify("e1", "rejected"),
        "POST",
        "/events/e1/verification",
        {"event": {"id": "e1"}},
        {"id": "e1"},
        {"verification": "rejected"},
        None,
    ),
    (
        "users.list",
        lambda c: c.users.list(q="driver", limit=10),
        "GET",
        "/users",
        {"users": []},
        [],
        None,
        {"q": "driver", "limit": "10"},
    ),
    (
        "users.get",
        lambda c: c.users.get("u1"),
        "GET",
        "/users/u1",
        {"user": {"userId": "u1"}},
        {"userId": "u1"},
        None,
        None,
    ),
    ("users.delete", lambda c: c.users.delete("u1"), "DELETE", "/users/u1", {}, None, None, None),
    (
        "users.search",
        lambda c: c.users.search(38.7, -9.1, radius=500),
        "GET",
        "/search/users",
        {"users": [{"userId": "u1", "distance": 3}]},
        [{"userId": "u1", "distance": 3}],
        None,
        {"near": "38.7,-9.1", "radius": "500"},
    ),
    (
        "beacons.list",
        lambda c: c.beacons.list(tag="door"),
        "GET",
        "/beacons",
        {"beacons": []},
        [],
        None,
        {"tag": "door"},
    ),
    (
        "beacons.create",
        lambda c: c.beacons.create(
            tag="door",
            external_id="b1",
            type="ibeacon",
            uuid="f7826da6-4fa2-4e98-8024-bc5b71e0893e",
            major=1,
            minor="2",
            location=(38.7, -9.1),
        ),
        "POST",
        "/beacons",
        {"beacon": {"id": "b1"}},
        {"id": "b1"},
        {
            "tag": "door",
            "externalId": "b1",
            "type": "ibeacon",
            "uuid": "f7826da6-4fa2-4e98-8024-bc5b71e0893e",
            "major": 1,
            "minor": "2",
            "location": {"type": "Point", "coordinates": [-9.1, 38.7]},
        },
        None,
    ),
    (
        "beacons.get",
        lambda c: c.beacons.get("door", "b1"),
        "GET",
        "/beacons/door/b1",
        {"beacon": {"id": "b1"}},
        {"id": "b1"},
        None,
        None,
    ),
    (
        "beacons.upsert",
        lambda c: c.beacons.upsert("door", "b1", type="eddystone", uid="0" * 20, instance="a" * 12),
        "PUT",
        "/beacons/door/b1",
        {"beacon": {"id": "b1"}},
        {"id": "b1"},
        {"type": "eddystone", "uid": "0" * 20, "instance": "a" * 12},
        None,
    ),
    (
        "beacons.delete",
        lambda c: c.beacons.delete("door", "b1"),
        "DELETE",
        "/beacons/door/b1",
        {},
        None,
        None,
        None,
    ),
    (
        "places.list",
        lambda c: c.places.list(limit=3),
        "GET",
        "/places",
        {"places": []},
        [],
        None,
        {"limit": "3"},
    ),
    (
        "places.create",
        lambda c: c.places.create(
            name="HQ",
            geometry=(38.7, -9.1),
            categories=["office"],
            chain={"slug": "acme", "name": "Acme"},
        ),
        "POST",
        "/places",
        {"place": {"id": "p1"}},
        {"id": "p1"},
        {
            "name": "HQ",
            "geometry": {"type": "Point", "coordinates": [-9.1, 38.7]},
            "categories": ["office"],
            "chain": {"slug": "acme", "name": "Acme"},
        },
        None,
    ),
    ("places.delete", lambda c: c.places.delete("p1"), "DELETE", "/places/p1", {}, None, None, None),
    (
        "fraud.block",
        lambda c: c.fraud.block(["u1", {"userId": "u2", "durationMs": 1000}], description="spoofing"),
        "POST",
        "/fraud/block",
        {"blocked": 2},
        {"blocked": 2},
        {
            "items": [
                {"userId": "u1", "description": "spoofing"},
                {"userId": "u2", "durationMs": 1000, "description": "spoofing"},
            ]
        },
        None,
    ),
    (
        "fraud.unblock",
        lambda c: c.fraud.unblock(["u1"]),
        "POST",
        "/fraud/unblock",
        {"unblocked": 1},
        {"unblocked": 1},
        {"items": [{"userId": "u1"}]},
        None,
    ),
    (
        "fraud.check",
        lambda c: c.fraud.check(
            latitude=38.7,
            longitude=-9.1,
            accuracy=5,
            speed=1.5,
            course=270,
            emulator=False,
            rooted=False,
            webdriver=True,
            ip="203.0.113.7",
            time_zone="Europe/Lisbon",
            recorded_at="2026-12-20T10:00:00Z",
        ),
        "POST",
        "/fraud/check",
        {
            "fraud": {"passed": False, "score": 40, "level": "medium", "wouldBlock": False, "device": DEVICE},
            "country": None,
        },
        {
            "fraud": {"passed": False, "score": 40, "level": "medium", "wouldBlock": False, "device": DEVICE},
            "country": None,
        },
        {
            "latitude": 38.7,
            "longitude": -9.1,
            "accuracy": 5,
            "speed": 1.5,
            "course": 270,
            "emulator": False,
            "rooted": False,
            "webdriver": True,
            "ip": "203.0.113.7",
            "timeZone": "Europe/Lisbon",
            "recordedAt": "2026-12-20T10:00:00Z",
        },
        None,
    ),
    (
        "fraud.get_user",
        lambda c: c.fraud.get_user("u1"),
        "GET",
        "/fraud/users/u1",
        {"userId": "u1", "fraud": {"passed": True, "score": 0, "level": "low"}, "signals": [{"id": "s1"}]},
        {"userId": "u1", "fraud": {"passed": True, "score": 0, "level": "low"}, "signals": [{"id": "s1"}]},
        None,
        None,
    ),
    (
        "fraud.list_signals",
        lambda c: c.fraud.list_signals(
            user_id="u1", code="fraud_emulator", since="2026-12-01T00:00:00Z", before="s9", limit=10
        ),
        "GET",
        "/fraud/signals",
        {"signals": [{"id": "s1", "code": "fraud_emulator", "weight": 40, "data": {}}]},
        [{"id": "s1", "code": "fraud_emulator", "weight": 40, "data": {}}],
        None,
        {
            "userId": "u1",
            "code": "fraud_emulator",
            "since": "2026-12-01T00:00:00Z",
            "before": "s9",
            "limit": "10",
        },
    ),
    ("fraud.list_signals empty", lambda c: c.fraud.list_signals(), "GET", "/fraud/signals", {}, [], None, {}),
    (
        "fraud.challenge",
        lambda c: c.fraud.challenge(platform="android", user_id="u1", device_id="d1"),
        "POST",
        "/fraud/challenge",
        {"nonce": NONCE, "expiresAt": "2026-12-25T10:05:00Z"},
        {"nonce": NONCE, "expiresAt": "2026-12-25T10:05:00Z"},
        {"platform": "android", "userId": "u1", "deviceId": "d1"},
        None,
    ),
    (
        "fraud.attest android",
        lambda c: c.fraud.attest(platform="android", user_id="u1", device_id="d1", nonce=NONCE, token="tok"),
        "POST",
        "/fraud/attest",
        {"verdict": "passed", "expiresAt": "2026-12-26T10:00:00Z"},
        {"verdict": "passed", "expiresAt": "2026-12-26T10:00:00Z"},
        {"platform": "android", "userId": "u1", "deviceId": "d1", "nonce": NONCE, "token": "tok"},
        None,
    ),
    (
        "fraud.attest ios",
        lambda c: c.fraud.attest(
            platform="ios", user_id="u1", device_id="d2", nonce=NONCE, key_id="a2V5", attestation="YXR0"
        ),
        "POST",
        "/fraud/attest",
        {"verdict": "unknown", "expiresAt": None},
        {"verdict": "unknown", "expiresAt": None},
        {
            "platform": "ios",
            "userId": "u1",
            "deviceId": "d2",
            "nonce": NONCE,
            "keyId": "a2V5",
            "attestation": "YXR0",
        },
        None,
    ),
]


@pytest.mark.parametrize(
    ("call", "method", "path", "response", "expected", "sent_body", "sent_query"),
    [case[1:] for case in CASES],
    ids=[case[0] for case in CASES],
)
def test_endpoint(
    client: MapSocket,
    mock: respx.MockRouter,
    call: Call,
    method: str,
    path: str,
    response: Dict[str, Any],
    expected: Any,
    sent_body: Optional[Any],
    sent_query: Optional[Dict[str, str]],
) -> None:
    status = 204 if method == "DELETE" else 200
    route = getattr(mock, method.lower())(path).respond(status, json=response if status != 204 else None)
    assert call(client) == expected
    assert route.call_count == 1
    request = route.calls.last.request
    if sent_body is not None:
        assert json.loads(request.content) == sent_body
    elif method in ("GET", "DELETE"):
        assert request.content == b""
    if sent_query is not None:
        assert dict(request.url.params) == sent_query


def test_import_csv_sends_text_csv(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.post("/geofences/import").respond(200, json={"imported": 1, "created": 1, "updated": 0})
    csv = "tag,externalId,type,latitude,longitude,radius\nstore,s1,circle,38.7,-9.1,100\n"
    assert client.geofences.import_csv(csv) == {"imported": 1, "created": 1, "updated": 0}
    request = route.calls.last.request
    assert request.headers["content-type"] == "text/csv"
    assert request.content == csv.encode()


def test_track_sends_device_signals(client: MapSocket, mock: respx.MockRouter) -> None:
    fraud = {"passed": True, "score": 30, "level": "medium", "signals": [{"code": "fraud_new", "weight": 30}]}
    route = mock.post("/track").respond(
        200, json={"user": {"userId": "u1", "fraud": fraud}, "events": [{"type": "user.failed_fraud_check"}]}
    )
    result = client.track(
        user_id="u1", latitude=1, longitude=2, speed=0, course=0, emulator=True, rooted=True, webdriver=False
    )
    assert json.loads(route.calls.last.request.content) == {
        "userId": "u1",
        "latitude": 1,
        "longitude": 2,
        "speed": 0,
        "course": 0,
        "emulator": True,
        "rooted": True,
        "webdriver": False,
    }
    assert result["user"]["fraud"]["score"] == 30
    assert FraudLevel.parse(result["user"]["fraud"]["level"]) is FraudLevel.MEDIUM
    assert FraudSignalCode.parse(result["user"]["fraud"]["signals"][0]["code"]) == "fraud_new"
    assert EventType.parse(result["events"][0]["type"]) is EventType.FAILED_FRAUD_CHECK
    assert EventType.parse("user.blocked") is EventType.BLOCKED
    assert EventType.parse("user.unblocked") is EventType.UNBLOCKED
    assert FraudSignalCode.parse("fraud_ip_tor") is FraudSignalCode.IP_TOR
    assert FraudSignalCode.parse("fraud_integrity_failed") is FraudSignalCode.INTEGRITY_FAILED
    assert FraudSignalCode.parse("fraud_attestation_failed") is FraudSignalCode.ATTESTATION_FAILED
    assert FraudSignalCode.parse("fraud_no_attestation") is FraudSignalCode.NO_ATTESTATION
    assert FraudSignalCode.parse("fraud_timezone_mismatch") is FraudSignalCode.TIMEZONE_MISMATCH
    assert len(FraudSignalCode) == 26


def test_track_sends_time_zone(client: MapSocket, mock: respx.MockRouter) -> None:
    device = {"platform": "ios", "verdict": "passed", "attestedAt": "2026-12-25T09:00:00Z", "expiresAt": None}
    route = mock.post("/track").respond(200, json={"user": {"userId": "u1", "fraud": {"device": device}}})
    result = client.track(user_id="u1", latitude=1, longitude=2, time_zone="Asia/Karachi")
    assert json.loads(route.calls.last.request.content) == {
        "userId": "u1",
        "latitude": 1,
        "longitude": 2,
        "timeZone": "Asia/Karachi",
    }
    assert result["user"]["fraud"]["device"] == device


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (402, "plan_limit"),
        (409, "attestation_off"),
        (409, "attestation_not_configured"),
        (409, "attestation_key_unknown"),
        (400, "invalid_nonce"),
        (400, "invalid_attestation"),
    ],
)
def test_attestation_errors(client: MapSocket, mock: respx.MockRouter, status: int, code: str) -> None:
    error = {"error": {"code": code, "message": code}}
    challenge = mock.post("/fraud/challenge").respond(status, json=error)
    attest = mock.post("/fraud/attest").respond(status, json=error)
    with pytest.raises(MapSocketError) as info:
        client.fraud.challenge(platform="ios", user_id="u1", device_id="d1")
    assert (info.value.status, info.value.code) == (status, code)
    with pytest.raises(MapSocketError) as info:
        client.fraud.attest(
            platform="ios", user_id="u1", device_id="d1", nonce=NONCE, key_id="k", assertion="a"
        )
    assert (info.value.status, info.value.code) == (status, code)
    assert challenge.call_count == 1 and attest.call_count == 1


def test_fraud_get_user_escapes_and_defaults_signals(client: MapSocket, mock: respx.MockRouter) -> None:
    route = mock.get(url__regex=r".*/fraud/users/a%2Fb%20c$").respond(
        200, json={"userId": "a/b c", "fraud": {}}
    )
    assert client.fraud.get_user("a/b c") == {"userId": "a/b c", "fraud": {}, "signals": []}
    assert route.called


@pytest.mark.parametrize("user_id", [".", ".."])
def test_dot_segments_are_refused(client: MapSocket, mock: respx.MockRouter, user_id: str) -> None:
    route = mock.route().respond(200, json={})
    with pytest.raises(MapSocketError) as info:
        client.fraud.get_user(user_id)
    assert info.value.code == "invalid_request"
    with pytest.raises(MapSocketError):
        client.users.delete(user_id)
    assert not route.called


def test_tracked_user_has_recorded_at_and_last_seen_at(client: MapSocket, mock: respx.MockRouter) -> None:
    user: TrackedUser = {
        "userId": "u1",
        "lastSeenAt": "2026-12-27T10:00:05.000Z",
        "recordedAt": "2026-12-27T10:00:00.000Z",
    }
    mock.get("/users/u1").respond(200, json={"user": user})
    got = client.users.get("u1")
    assert got["recordedAt"] == "2026-12-27T10:00:00.000Z"
    assert got["lastSeenAt"] == "2026-12-27T10:00:05.000Z"

    mock.get("/users/u2").respond(200, json={"user": {"userId": "u2", "recordedAt": None}})
    assert client.users.get("u2")["recordedAt"] is None
