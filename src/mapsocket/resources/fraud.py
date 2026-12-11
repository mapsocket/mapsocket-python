from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Union, cast

from .._core import Request
from ..types import FraudBlockItem, FraudBlockResult, FraudUnblockResult
from ._base import AsyncResource, SyncResource

__all__ = ["AsyncFraud", "Fraud"]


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


class Fraud(SyncResource):
    """Block and unblock tracked users (secret key). Blocked users fail the fraud check."""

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
