from __future__ import annotations

from typing import Any, Dict, List, Literal, Mapping, Optional, Union, cast

from .._core import NOT_GIVEN, NotGiven, Request, compact, path_segment, query, to_point
from ..types import Beacon, LatLng
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncBeacons", "Beacons"]

BeaconType = Literal["ibeacon", "eddystone"]


def _body(
    *,
    type: BeaconType,
    tag: Optional[str] = None,
    external_id: Optional[str] = None,
    uuid: Union[str, NotGiven] = NOT_GIVEN,
    major: Union[str, int, NotGiven] = NOT_GIVEN,
    minor: Union[str, int, NotGiven] = NOT_GIVEN,
    uid: Union[str, NotGiven] = NOT_GIVEN,
    instance: Union[str, NotGiven] = NOT_GIVEN,
    description: Union[str, NotGiven] = NOT_GIVEN,
    metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
    enabled: Union[bool, NotGiven] = NOT_GIVEN,
    location: Union[LatLng, Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
) -> Dict[str, Any]:
    body = compact(
        {
            "type": type,
            "uuid": uuid,
            "major": major,
            "minor": minor,
            "uid": uid,
            "instance": instance,
            "description": description,
            "metadata": dict(metadata) if isinstance(metadata, Mapping) else metadata,
            "enabled": enabled,
            "location": location
            if location is None or isinstance(location, NotGiven)
            else to_point(location),
        }
    )
    if tag is not None:
        body["tag"] = tag
    if external_id is not None:
        body["externalId"] = external_id
    return body


def _one(tag: str, external_id: str) -> str:
    return f"/beacons/{path_segment(tag)}/{path_segment(external_id)}"


def _list(tag: Optional[str], external_id: Optional[str], limit: Optional[int]) -> Request:
    return Request(
        "GET",
        "/beacons",
        params=query({"tag": tag, "externalId": external_id, "limit": limit}),
        unwrap="beacons",
    )


class Beacons(SyncResource):
    """Bluetooth beacons (iBeacon or Eddystone) that fire ``user.entered_beacon`` / ``user.exited_beacon``."""

    def list(
        self, *, tag: Optional[str] = None, external_id: Optional[str] = None, limit: Optional[int] = None
    ) -> List[Beacon]:
        """``GET /v1/beacons``, newest first. ``limit`` defaults to 100 (max 1000)."""
        return cast(List[Beacon], self._t.send(_list(tag, external_id, limit)))

    def create(
        self,
        *,
        tag: str,
        external_id: str,
        type: BeaconType,
        uuid: Union[str, NotGiven] = NOT_GIVEN,
        major: Union[str, int, NotGiven] = NOT_GIVEN,
        minor: Union[str, int, NotGiven] = NOT_GIVEN,
        uid: Union[str, NotGiven] = NOT_GIVEN,
        instance: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        location: Union[LatLng, Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
    ) -> Beacon:
        """``POST /v1/beacons`` (creates, or updates the beacon with this tag and externalId).

        iBeacon: ``uuid``, ``major``, ``minor``. Eddystone: ``uid`` (20 hex chars) and ``instance`` (12 hex chars).
        """
        body = _body(
            tag=tag,
            external_id=external_id,
            type=type,
            uuid=uuid,
            major=major,
            minor=minor,
            uid=uid,
            instance=instance,
            description=description,
            metadata=metadata,
            enabled=enabled,
            location=location,
        )
        return cast(Beacon, self._t.send(Request("POST", "/beacons", json=body, unwrap="beacon")))

    def get(self, tag: str, external_id: str) -> Beacon:
        """``GET /v1/beacons/{tag}/{externalId}``."""
        return cast(Beacon, self._t.send(Request("GET", _one(tag, external_id), unwrap="beacon")))

    def upsert(
        self,
        tag: str,
        external_id: str,
        *,
        type: BeaconType,
        uuid: Union[str, NotGiven] = NOT_GIVEN,
        major: Union[str, int, NotGiven] = NOT_GIVEN,
        minor: Union[str, int, NotGiven] = NOT_GIVEN,
        uid: Union[str, NotGiven] = NOT_GIVEN,
        instance: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        location: Union[LatLng, Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
    ) -> Beacon:
        """``PUT /v1/beacons/{tag}/{externalId}``: create or replace."""
        body = _body(
            type=type,
            uuid=uuid,
            major=major,
            minor=minor,
            uid=uid,
            instance=instance,
            description=description,
            metadata=metadata,
            enabled=enabled,
            location=location,
        )
        return cast(Beacon, self._t.send(Request("PUT", _one(tag, external_id), json=body, unwrap="beacon")))

    def delete(self, tag: str, external_id: str) -> None:
        """``DELETE /v1/beacons/{tag}/{externalId}``."""
        self._t.send(Request("DELETE", _one(tag, external_id)))


class AsyncBeacons(AsyncResource):
    """Async version of :class:`Beacons`."""

    async def list(
        self, *, tag: Optional[str] = None, external_id: Optional[str] = None, limit: Optional[int] = None
    ) -> List[Beacon]:
        return cast(List[Beacon], await self._t.send(_list(tag, external_id, limit)))

    async def create(
        self,
        *,
        tag: str,
        external_id: str,
        type: BeaconType,
        uuid: Union[str, NotGiven] = NOT_GIVEN,
        major: Union[str, int, NotGiven] = NOT_GIVEN,
        minor: Union[str, int, NotGiven] = NOT_GIVEN,
        uid: Union[str, NotGiven] = NOT_GIVEN,
        instance: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        location: Union[LatLng, Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
    ) -> Beacon:
        body = _body(
            tag=tag,
            external_id=external_id,
            type=type,
            uuid=uuid,
            major=major,
            minor=minor,
            uid=uid,
            instance=instance,
            description=description,
            metadata=metadata,
            enabled=enabled,
            location=location,
        )
        return cast(Beacon, await self._t.send(Request("POST", "/beacons", json=body, unwrap="beacon")))

    async def get(self, tag: str, external_id: str) -> Beacon:
        return cast(Beacon, await self._t.send(Request("GET", _one(tag, external_id), unwrap="beacon")))

    async def upsert(
        self,
        tag: str,
        external_id: str,
        *,
        type: BeaconType,
        uuid: Union[str, NotGiven] = NOT_GIVEN,
        major: Union[str, int, NotGiven] = NOT_GIVEN,
        minor: Union[str, int, NotGiven] = NOT_GIVEN,
        uid: Union[str, NotGiven] = NOT_GIVEN,
        instance: Union[str, NotGiven] = NOT_GIVEN,
        description: Union[str, NotGiven] = NOT_GIVEN,
        metadata: Union[Mapping[str, Union[str, float, bool, None]], NotGiven] = NOT_GIVEN,
        enabled: Union[bool, NotGiven] = NOT_GIVEN,
        location: Union[LatLng, Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
    ) -> Beacon:
        body = _body(
            type=type,
            uuid=uuid,
            major=major,
            minor=minor,
            uid=uid,
            instance=instance,
            description=description,
            metadata=metadata,
            enabled=enabled,
            location=location,
        )
        return cast(
            Beacon, await self._t.send(Request("PUT", _one(tag, external_id), json=body, unwrap="beacon"))
        )

    async def delete(self, tag: str, external_id: str) -> None:
        await self._t.send(Request("DELETE", _one(tag, external_id)))
