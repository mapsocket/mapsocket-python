from __future__ import annotations

from typing import Any, Dict, List, Union

import httpx
import pytest
import respx

from mapsocket import AsyncMapSocket, MapSocket, MapSocketError
from mapsocket._core import INITIAL_BACKOFF, MAX_BACKOFF

from .conftest import KEY

RATE_LIMITED = {"error": {"code": "rate_limited", "message": "Too many requests for this key. Retry in 2s."}}


def test_retries_429_rate_limited_honouring_retry_after(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/users").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "2"}),
            httpx.Response(200, json={"users": [{"userId": "u1"}]}),
        ]
    )
    assert client.users.list() == [{"userId": "u1"}]
    assert route.call_count == 2
    assert len(sleeps) == 1
    assert 2.0 <= sleeps[0] <= 2.25


def test_gives_up_after_three_retries(client: MapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.post("/track").respond(429, json=RATE_LIMITED, headers={"Retry-After": "1"})
    with pytest.raises(MapSocketError) as info:
        client.track(user_id="u1", latitude=1, longitude=2)
    assert route.call_count == 4  # first attempt + 3 retries
    assert len(sleeps) == 3
    assert info.value.status == 429
    assert info.value.code == "rate_limited"
    assert info.value.retry_after == 1.0


def test_429_quota_exceeded_is_not_retried(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    payload = {"error": {"code": "monthly_quota_exceeded", "message": "Upgrade to keep going."}}
    route = mock.get("/context").respond(429, json=payload)
    with pytest.raises(MapSocketError) as info:
        client.context(1, 2)
    assert info.value.code == "monthly_quota_exceeded"
    assert route.call_count == 1
    assert sleeps == []


@pytest.mark.parametrize("status", [502, 503, 504])
def test_retries_gateway_errors_with_exponential_backoff(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], status: int
) -> None:
    route = mock.get("/users").mock(
        side_effect=[
            httpx.Response(status),
            httpx.Response(status),
            httpx.Response(status),
            httpx.Response(200, json={"users": []}),
        ]
    )
    assert client.users.list() == []
    assert route.call_count == 4
    assert len(sleeps) == 3
    for attempt, delay in enumerate(sleeps):
        cap = min(MAX_BACKOFF, INITIAL_BACKOFF * 2**attempt)
        assert cap / 2 <= delay <= cap


@pytest.mark.parametrize("status", [400, 401, 403, 404, 500])
def test_never_retries_other_statuses(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], status: int
) -> None:
    route = mock.get("/users").respond(status, json={"error": {"code": "x", "message": "y"}})
    with pytest.raises(MapSocketError):
        client.users.list()
    assert route.call_count == 1
    assert sleeps == []


def test_retries_network_errors(client: MapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.get("/users").mock(
        side_effect=[httpx.ConnectError("connection refused"), httpx.Response(200, json={"users": []})]
    )
    assert client.users.list() == []
    assert route.call_count == 2
    assert len(sleeps) == 1


def test_network_error_after_retries(client: MapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    mock.get("/users").mock(side_effect=httpx.ConnectError("connection refused"))
    with pytest.raises(MapSocketError) as info:
        client.users.list()
    assert info.value.status == 0
    assert info.value.code == "network_error"
    assert isinstance(info.value.__cause__, httpx.ConnectError)
    assert len(sleeps) == 3


def test_timeout_maps_to_timeout_code(client: MapSocket, mock: respx.MockRouter) -> None:
    mock.get("/users").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(MapSocketError) as info:
        client.users.list()
    assert (info.value.status, info.value.code) == (0, "timeout")


def test_max_retries_zero_disables_retrying(mock: respx.MockRouter) -> None:
    sleeps: List[float] = []
    with MapSocket(KEY, max_retries=0) as client:
        client._transport.sleep = sleeps.append
        route = mock.get("/users").respond(503)
        with pytest.raises(MapSocketError):
            client.users.list()
    assert route.call_count == 1
    assert sleeps == []


def test_very_long_retry_after_is_not_waited_out(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/users").respond(429, json=RATE_LIMITED, headers={"Retry-After": "3600"})
    with pytest.raises(MapSocketError) as info:
        client.users.list()
    assert info.value.retry_after == 3600
    assert route.call_count == 1
    assert sleeps == []


def test_retry_after_http_date(client: MapSocket, mock: respx.MockRouter, sleeps: List[float]) -> None:
    mock.get("/users").mock(
        side_effect=[
            httpx.Response(503, headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}),
            httpx.Response(200, json={"users": []}),
        ]
    )
    client.users.list()
    assert len(sleeps) == 1 and sleeps[0] <= 0.25  # a date in the past: retry right away


ATTEST: Dict[str, Any] = {
    "platform": "android",
    "user_id": "u1",
    "device_id": "d1",
    "nonce": "n",
    "token": "t",
}
INVALID_NONCE = {"error": {"code": "invalid_nonce", "message": "nonce used"}}


@pytest.mark.parametrize(
    "first",
    [
        httpx.Response(503, json={"error": {"code": "unavailable", "message": "down"}}),
        httpx.ReadTimeout("slow"),
    ],
    ids=["503", "timeout"],
)
def test_attest_is_not_retried_after_an_error_that_may_have_reached_the_api(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float], first: Union[httpx.Response, Exception]
) -> None:
    route = mock.post("/fraud/attest").mock(side_effect=[first, httpx.Response(400, json=INVALID_NONCE)])
    with pytest.raises(MapSocketError) as info:
        client.fraud.attest(**ATTEST)
    assert info.value.code != "invalid_nonce"
    assert info.value.status in (503, 0)
    assert route.call_count == 1
    assert sleeps == []


def test_attest_is_retried_after_429_rate_limited(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/fraud/attest").mock(
        side_effect=[
            httpx.Response(429, json=RATE_LIMITED, headers={"Retry-After": "1"}),
            httpx.Response(200, json={"verdict": "passed", "expiresAt": None}),
        ]
    )
    assert client.fraud.attest(**ATTEST)["verdict"] == "passed"
    assert route.call_count == 2
    assert len(sleeps) == 1


def test_challenge_keeps_the_usual_retries(
    client: MapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/fraud/challenge").mock(
        side_effect=[
            httpx.Response(503, json={"error": {"code": "unavailable", "message": "down"}}),
            httpx.Response(200, json={"nonce": "n", "expiresAt": "2026-12-25T10:05:00Z"}),
        ]
    )
    assert client.fraud.challenge(platform="android", user_id="u1", device_id="d1")["nonce"] == "n"
    assert route.call_count == 2


@pytest.mark.anyio
async def test_async_attest_is_not_retried_after_503(
    aclient: AsyncMapSocket, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/fraud/attest").mock(
        side_effect=[
            httpx.Response(503, json={"error": {"code": "unavailable", "message": "down"}}),
            httpx.Response(400, json=INVALID_NONCE),
        ]
    )
    with pytest.raises(MapSocketError) as info:
        await aclient.fraud.attest(**ATTEST)
    assert info.value.status == 503
    assert route.call_count == 1
