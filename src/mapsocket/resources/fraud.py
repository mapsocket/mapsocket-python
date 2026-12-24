from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Union, cast

from .._core import NOT_GIVEN, DateLike, NotGiven, Request, compact, fix_body, path_segment, query
from ..types import (
    BeaconSighting,
    DeviceType,
    FraudAttestResult,
    FraudBlockItem,
    FraudBlockResult,
    FraudChallenge,
    FraudCheckResult,
    FraudPlatform,
    FraudSignalRecord,
    FraudUnblockResult,
    FraudUserResult,
)
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncFraud", "Fraud"]


def _user(user_id: str) -> Request:
    return Request("GET", f"/fraud/users/{path_segment(user_id)}")


def _signals(
    user_id: Optional[str],
    code: Optional[str],
    since: Optional[DateLike],
    before: Optional[str],
    limit: Optional[int],
) -> Request:
    params = query({"userId": user_id, "code": code, "since": since, "before": before, "limit": limit})
    return Request("GET", "/fraud/signals", params=params, unwrap="signals")


def _user_result(body: Any) -> FraudUserResult:
    out = cast(FraudUserResult, body)
    if isinstance(body, dict) and body.get("signals") is None:
        out["signals"] = []
    return out


def _block(
    users: Sequence[Union[str, FraudBlockItem]], duration_ms: Optional[int], description: Optional[str]
) -> Request:
    items: List[Dict[str, Any]] = []
    for u in users:
        item: Dict[str, Any] = dict(u) if isinstance(u, Mapping) else {"userId": u}
        if duration_ms is not None:
            item.setdefault("durationMs", duration_ms)
        if description is not None:
            item.setdefault("description", description)
        items.append(item)
    return Request("POST", "/fraud/block", json={"items": items})


def _unblock(user_ids: Sequence[str]) -> Request:
    return Request("POST", "/fraud/unblock", json={"items": [{"userId": u} for u in user_ids]})


def _challenge(platform: FraudPlatform, user_id: str, device_id: str) -> Request:
    return Request(
        "POST", "/fraud/challenge", json={"platform": platform, "userId": user_id, "deviceId": device_id}
    )


def _attest(
    platform: FraudPlatform,
    user_id: str,
    device_id: str,
    nonce: str,
    token: Union[str, NotGiven],
    key_id: Union[str, NotGiven],
    attestation: Union[str, NotGiven],
    assertion: Union[str, NotGiven],
) -> Request:
    body = compact(
        {
            "platform": platform,
            "userId": user_id,
            "deviceId": device_id,
            "nonce": nonce,
            "token": token,
            "keyId": key_id,
            "attestation": attestation,
            "assertion": assertion,
        }
    )
    # The nonce is single use: a retry after an attempt that reached the API would only get invalid_nonce.
    return Request("POST", "/fraud/attest", json=body, retry_unsafe=True)


class Fraud(SyncResource):
    """Fraud checks (secret key): score a fix, read a user's fraud state and signals, block and unblock users.
    Blocked users fail the fraud check. ``challenge`` and ``attest`` relay device attestation (either key)."""

    def check(
        self,
        *,
        user_id: Union[str, NotGiven] = NOT_GIVEN,
        latitude: float,
        longitude: float,
        accuracy: Union[float, NotGiven] = NOT_GIVEN,
        device_id: Union[str, NotGiven] = NOT_GIVEN,
        stopped: Union[bool, NotGiven] = NOT_GIVEN,
        foreground: Union[bool, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        device_type: Union[DeviceType, NotGiven] = NOT_GIVEN,
        device_os: Union[str, NotGiven] = NOT_GIVEN,
        device_make: Union[str, NotGiven] = NOT_GIVEN,
        device_model: Union[str, NotGiven] = NOT_GIVEN,
        mocked: Union[bool, NotGiven] = NOT_GIVEN,
        speed: Union[float, NotGiven] = NOT_GIVEN,
        course: Union[float, NotGiven] = NOT_GIVEN,
        emulator: Union[bool, NotGiven] = NOT_GIVEN,
        rooted: Union[bool, NotGiven] = NOT_GIVEN,
        webdriver: Union[bool, NotGiven] = NOT_GIVEN,
        ip: Union[str, NotGiven] = NOT_GIVEN,
        time_zone: Union[str, NotGiven] = NOT_GIVEN,
        beacons: Union[Sequence[BeaconSighting], NotGiven] = NOT_GIVEN,
        recorded_at: Union[DateLike, NotGiven] = NOT_GIVEN,
        updated_at: Union[DateLike, NotGiven] = NOT_GIVEN,
    ) -> FraudCheckResult:
        """``POST /v1/fraud/check`` (paid plans): score a fix the way ``track`` would, without storing it or changing
        the user. With ``user_id``, the user's recent fixes and block state count. Counts as an API call.
        """
        body = fix_body(
            user_id=user_id,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            device_id=device_id,
            stopped=stopped,
            foreground=foreground,
            description=description,
            metadata=metadata,
            device_type=device_type,
            device_os=device_os,
            device_make=device_make,
            device_model=device_model,
            mocked=mocked,
            speed=speed,
            course=course,
            emulator=emulator,
            rooted=rooted,
            webdriver=webdriver,
            ip=ip,
            time_zone=time_zone,
            beacons=beacons,
            recorded_at=recorded_at,
            updated_at=updated_at,
        )
        return cast(FraudCheckResult, self._t.send(Request("POST", "/fraud/check", json=body)))

    def get_user(self, user_id: str) -> FraudUserResult:
        """``GET /v1/fraud/users/{userId}``: the user's current fraud state and their latest signals (up to 50)."""
        return _user_result(self._t.send(_user(user_id)))

    def list_signals(
        self,
        *,
        user_id: Optional[str] = None,
        code: Optional[str] = None,
        since: Optional[DateLike] = None,
        before: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[FraudSignalRecord]:
        """``GET /v1/fraud/signals``: the signals that fired, newest first.

        ``limit`` is 1-100 (default 50). To page back, pass ``before`` = the last signal's ``id``.
        """
        return cast(
            List[FraudSignalRecord], self._t.send(_signals(user_id, code, since, before, limit)) or []
        )

    def challenge(self, *, platform: FraudPlatform, user_id: str, device_id: str) -> FraudChallenge:
        """``POST /v1/fraud/challenge`` (paid plans, either key, not an API call): a single-use nonce, valid 5 minutes,
        for one attestation by this user's device.

        Attestation normally runs inside the MapSocket mobile SDKs; this is for relaying it through your server for
        your own app. At most 10 a minute per device (429 ``rate_limited``).
        """
        return cast(FraudChallenge, self._t.send(_challenge(platform, user_id, device_id)))

    def attest(
        self,
        *,
        platform: FraudPlatform,
        user_id: str,
        device_id: str,
        nonce: str,
        token: Union[str, NotGiven] = NOT_GIVEN,
        key_id: Union[str, NotGiven] = NOT_GIVEN,
        attestation: Union[str, NotGiven] = NOT_GIVEN,
        assertion: Union[str, NotGiven] = NOT_GIVEN,
    ) -> FraudAttestResult:
        """``POST /v1/fraud/attest`` (paid plans, either key, not an API call): check what the device produced with a
        :meth:`challenge` nonce and store its verdict, which the integrity signals then use.

        Android sends ``token`` (from ``IntegrityManager.requestIntegrityToken``, classic request). iOS sends
        ``key_id`` and ``attestation`` the first time a key is used, then ``key_id`` and ``assertion`` (all base64);
        the clientDataHash is SHA-256 of the nonce's UTF-8 bytes. Attestation normally runs inside the MapSocket
        mobile SDKs; this is for relaying it through your server.

        Errors: 409 ``attestation_off``, ``attestation_not_configured`` or ``attestation_key_unknown``; 400
        ``invalid_nonce`` (the nonce is used up either way: get a new one) or ``invalid_attestation``. Retried only
        after 429 ``rate_limited``, never after a timeout, network error or 5xx that may have reached the API.
        """
        req = _attest(platform, user_id, device_id, nonce, token, key_id, attestation, assertion)
        return cast(FraudAttestResult, self._t.send(req))

    def block(
        self,
        users: Sequence[Union[str, FraudBlockItem]],
        *,
        duration_ms: Optional[int] = None,
        description: Optional[str] = None,
    ) -> FraudBlockResult:
        """``POST /v1/fraud/block`` for 1-500 users: user ids, or ``{"userId", "durationMs", "description"}`` dicts.

        ``duration_ms`` / ``description`` apply to every user that doesn't set its own. No duration: until unblocked.
        """
        return cast(FraudBlockResult, self._t.send(_block(users, duration_ms, description)))

    def unblock(self, user_ids: Sequence[str]) -> FraudUnblockResult:
        """``POST /v1/fraud/unblock`` for 1-500 user ids."""
        return cast(FraudUnblockResult, self._t.send(_unblock(user_ids)))


class AsyncFraud(AsyncResource):
    """Async version of :class:`Fraud`."""

    async def check(
        self,
        *,
        user_id: Union[str, NotGiven] = NOT_GIVEN,
        latitude: float,
        longitude: float,
        accuracy: Union[float, NotGiven] = NOT_GIVEN,
        device_id: Union[str, NotGiven] = NOT_GIVEN,
        stopped: Union[bool, NotGiven] = NOT_GIVEN,
        foreground: Union[bool, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Any], NotGiven] = NOT_GIVEN,
        device_type: Union[DeviceType, NotGiven] = NOT_GIVEN,
        device_os: Union[str, NotGiven] = NOT_GIVEN,
        device_make: Union[str, NotGiven] = NOT_GIVEN,
        device_model: Union[str, NotGiven] = NOT_GIVEN,
        mocked: Union[bool, NotGiven] = NOT_GIVEN,
        speed: Union[float, NotGiven] = NOT_GIVEN,
        course: Union[float, NotGiven] = NOT_GIVEN,
        emulator: Union[bool, NotGiven] = NOT_GIVEN,
        rooted: Union[bool, NotGiven] = NOT_GIVEN,
        webdriver: Union[bool, NotGiven] = NOT_GIVEN,
        ip: Union[str, NotGiven] = NOT_GIVEN,
        time_zone: Union[str, NotGiven] = NOT_GIVEN,
        beacons: Union[Sequence[BeaconSighting], NotGiven] = NOT_GIVEN,
        recorded_at: Union[DateLike, NotGiven] = NOT_GIVEN,
        updated_at: Union[DateLike, NotGiven] = NOT_GIVEN,
    ) -> FraudCheckResult:
        body = fix_body(
            user_id=user_id,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            device_id=device_id,
            stopped=stopped,
            foreground=foreground,
            description=description,
            metadata=metadata,
            device_type=device_type,
            device_os=device_os,
            device_make=device_make,
            device_model=device_model,
            mocked=mocked,
            speed=speed,
            course=course,
            emulator=emulator,
            rooted=rooted,
            webdriver=webdriver,
            ip=ip,
            time_zone=time_zone,
            beacons=beacons,
            recorded_at=recorded_at,
            updated_at=updated_at,
        )
        return cast(FraudCheckResult, await self._t.send(Request("POST", "/fraud/check", json=body)))

    async def get_user(self, user_id: str) -> FraudUserResult:
        return _user_result(await self._t.send(_user(user_id)))

    async def list_signals(
        self,
        *,
        user_id: Optional[str] = None,
        code: Optional[str] = None,
        since: Optional[DateLike] = None,
        before: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[FraudSignalRecord]:
        return cast(
            List[FraudSignalRecord], await self._t.send(_signals(user_id, code, since, before, limit)) or []
        )

    async def challenge(self, *, platform: FraudPlatform, user_id: str, device_id: str) -> FraudChallenge:
        return cast(FraudChallenge, await self._t.send(_challenge(platform, user_id, device_id)))

    async def attest(
        self,
        *,
        platform: FraudPlatform,
        user_id: str,
        device_id: str,
        nonce: str,
        token: Union[str, NotGiven] = NOT_GIVEN,
        key_id: Union[str, NotGiven] = NOT_GIVEN,
        attestation: Union[str, NotGiven] = NOT_GIVEN,
        assertion: Union[str, NotGiven] = NOT_GIVEN,
    ) -> FraudAttestResult:
        req = _attest(platform, user_id, device_id, nonce, token, key_id, attestation, assertion)
        return cast(FraudAttestResult, await self._t.send(req))

    async def block(
        self,
        users: Sequence[Union[str, FraudBlockItem]],
        *,
        duration_ms: Optional[int] = None,
        description: Optional[str] = None,
    ) -> FraudBlockResult:
        return cast(FraudBlockResult, await self._t.send(_block(users, duration_ms, description)))

    async def unblock(self, user_ids: Sequence[str]) -> FraudUnblockResult:
        return cast(FraudUnblockResult, await self._t.send(_unblock(user_ids)))
