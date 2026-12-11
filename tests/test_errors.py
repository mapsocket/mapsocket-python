from __future__ import annotations

from typing import List

import pytest
import respx

from mapsocket import MapSocket, MapSocketError


def error(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (400, "invalid_input"),
        (400, "bad_request"),
        (401, "invalid_key"),
        (402, "plan_limit"),
        (403, "secret_key_required"),
        (403, "origin_not_allowed"),
        (404, "not_found"),
        (409, "conflict"),
        (429, "monthly_quota_exceeded"),
        (500, "internal_error"),
    ],
)
def test_maps_api_errors_without_retrying(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], status: int, code: str
) -> None:
    route = mock.get("/geofences").respond(status, json=error(code, f"{code} happened"))
    with pytest.raises(MapSocketError) as info:
        client.geofences.list()
    err = info.value
    assert (err.status, err.code, err.message) == (status, code, f"{code} happened")
    assert err.retry_after is None
    assert route.call_count == 1
    assert sleeps == []


def test_error_str_and_repr(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/users/nope").respond(404, json=error("not_found", "User not found"))
    with pytest.raises(MapSocketError) as info:
        client.users.get("nope")
    assert str(info.value) == "404 not_found: User not found"
    assert "status=404" in repr(info.value)


def test_non_json_error_body(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/users").respond(418, text="I'm a teapot")
    with pytest.raises(MapSocketError) as info:
        client.users.list()
    assert info.value.status == 418
    assert info.value.code == "http_418"
    assert info.value.message == "I'm a teapot"


def test_success_with_non_json_body_raises(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/users").respond(200, text="<html>")
    with pytest.raises(MapSocketError) as info:
        client.users.list()
    assert info.value.code == "invalid_response"


def test_error_is_an_exception() -> None:
    err = MapSocketError(429, "rate_limited", "slow down", retry_after=3)
    assert isinstance(err, Exception)
    assert err.retry_after == 3
