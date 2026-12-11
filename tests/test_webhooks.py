from __future__ import annotations

import json
import time

import pytest

from mapsocket import EventType, MapSocketError, WebhookVerificationError, verify_webhook
from mapsocket.webhooks import compute_signature

SECRET = "whsec_example"
PAYLOAD = {
    "id": "evt_0b7c9d1e2f3a4b5c6d7e8f9a0b1c2d3e",
    "type": "user.entered_geofence",
    "createdAt": "2026-12-01T09:30:00.000Z",
    "projectId": "p1",
    "event": {"id": "0b7c9d1e-2f3a-4b5c-6d7e-8f9a0b1c2d3e", "type": "user.entered_geofence", "userId": "u1"},
    "user": {"userId": "u1"},
}
BODY = json.dumps(PAYLOAD, separators=(",", ":")).encode()


def header(t: int, body: bytes = BODY, secret: str = SECRET) -> str:
    return f"t={t},v1={compute_signature(secret, t, body)}"


def test_valid_signature_returns_event() -> None:
    event = verify_webhook(BODY, header(int(time.time())), SECRET)
    assert event == PAYLOAD
    assert event["type"] == EventType.ENTERED_GEOFENCE


def test_matches_server_signing_scheme() -> None:
    # The API's own test: t=1700000000, body {"a":1} -> hex(HMAC-SHA256(secret, "1700000000.{"a":1}")).
    import hashlib
    import hmac

    expected = hmac.new(b"whsec", b'1700000000.{"a":1}', hashlib.sha256).hexdigest()
    assert compute_signature("whsec", 1700000000, b'{"a":1}') == expected


def test_accepts_str_body() -> None:
    assert verify_webhook(BODY.decode(), header(int(time.time())), SECRET)["id"] == PAYLOAD["id"]


def test_tampered_body_is_rejected() -> None:
    sig = header(int(time.time()))
    tampered = BODY.replace(b"u1", b"u2")
    with pytest.raises(WebhookVerificationError) as info:
        verify_webhook(tampered, sig, SECRET)
    assert info.value.code == "invalid_signature"
    assert info.value.status == 400
    assert isinstance(info.value, MapSocketError)


def test_tampered_timestamp_is_rejected() -> None:
    now = int(time.time())
    sig = header(now).replace(f"t={now}", f"t={now + 1}")
    with pytest.raises(WebhookVerificationError) as info:
        verify_webhook(BODY, sig, SECRET)
    assert info.value.code == "invalid_signature"


def test_wrong_secret_is_rejected() -> None:
    with pytest.raises(WebhookVerificationError) as info:
        verify_webhook(BODY, header(int(time.time()), secret="whsec_other"), SECRET)
    assert info.value.code == "invalid_signature"


def test_expired_signature_is_rejected() -> None:
    old = int(time.time()) - 301
    with pytest.raises(WebhookVerificationError) as info:
        verify_webhook(BODY, header(old), SECRET)
    assert info.value.code == "signature_expired"


def test_future_timestamp_outside_tolerance_is_rejected() -> None:
    with pytest.raises(WebhookVerificationError) as info:
        verify_webhook(BODY, header(int(time.time()) + 600), SECRET)
    assert info.value.code == "signature_expired"


def test_custom_tolerance() -> None:
    old = int(time.time()) - 1000
    assert verify_webhook(BODY, header(old), SECRET, tolerance_seconds=3600)["id"] == PAYLOAD["id"]
    assert verify_webhook(BODY, header(old), SECRET, tolerance_seconds=None)["id"] == PAYLOAD["id"]
    with pytest.raises(WebhookVerificationError):
        verify_webhook(BODY, header(old), SECRET, tolerance_seconds=60)


def test_frozen_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "time", lambda: 1_700_000_100.0)
    assert verify_webhook(BODY, header(1_700_000_000), SECRET)["type"] == "user.entered_geofence"
    with pytest.raises(WebhookVerificationError):
        verify_webhook(BODY, header(1_699_999_000), SECRET)


def test_any_matching_v1_is_accepted() -> None:
    t = int(time.time())
    sig = f"t={t},v1={'0' * 64},v1={compute_signature(SECRET, t, BODY)}"
    assert verify_webhook(BODY, sig, SECRET)["id"] == PAYLOAD["id"]


@pytest.mark.parametrize("value", [None, "", "garbage", "t=abc,v1=00", "t=123", "v1=deadbeef"])
def test_missing_or_malformed_header(value: str) -> None:
    with pytest.raises(WebhookVerificationError) as info:
        verify_webhook(BODY, value, SECRET)
    assert info.value.code == "invalid_signature_header"


def test_signed_but_not_json() -> None:
    body = b"not json"
    with pytest.raises(WebhookVerificationError) as info:
        verify_webhook(body, header(int(time.time()), body=body), SECRET)
    assert info.value.code == "invalid_payload"


def test_event_type_tolerates_unknown_values() -> None:
    assert EventType.parse("user.exited_geofence") is EventType.EXITED_GEOFENCE
    assert EventType.parse("user.some_future_event") == "user.some_future_event"
    assert str(EventType.STOPPED_TRIP) == "user.stopped_trip"
