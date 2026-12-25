from __future__ import annotations

import asyncio
import time
from typing import Any, Callable, Optional

import httpx

from ._core import (
    Config,
    Request,
    build_kwargs,
    decode,
    error_from_exception,
    error_from_response,
    retry_delay,
)
from ._core import should_retry as _should_retry
from ._errors import MapSocketError


class SyncTransport:
    def __init__(self, config: Config, http_client: Optional[httpx.Client] = None) -> None:
        self.config = config
        self._owns_client = http_client is None
        self.http = http_client or httpx.Client(timeout=config.timeout)
        self.sleep: Callable[[float], None] = time.sleep

    def send(self, req: Request) -> Any:
        attempt = 0
        while True:
            kwargs = build_kwargs(self.config, req)
            headers = {**self.config.headers, **kwargs.pop("headers", {})}
            try:
                response = self.http.request(
                    headers=headers,
                    timeout=self.config.timeout if req.timeout is None else req.timeout,
                    **kwargs,
                )
            except httpx.TransportError as exc:
                error = error_from_exception(exc)
                cause: Optional[BaseException] = exc
            else:
                if response.is_success:
                    return decode(response, req)
                error = error_from_response(response)
                cause = None
            delay = (
                retry_delay(attempt, error)
                if attempt < self.config.max_retries and _should_retry(error, req)
                else None
            )
            if delay is None:
                raise error from cause
            self.sleep(delay)
            attempt += 1

    def close(self) -> None:
        if self._owns_client:
            self.http.close()


class AsyncTransport:
    def __init__(self, config: Config, http_client: Optional[httpx.AsyncClient] = None) -> None:
        self.config = config
        self._owns_client = http_client is None
        self.http = http_client or httpx.AsyncClient(timeout=config.timeout)
        self.sleep: Callable[[float], Any] = asyncio.sleep

    async def send(self, req: Request) -> Any:
        attempt = 0
        while True:
            kwargs = build_kwargs(self.config, req)
            headers = {**self.config.headers, **kwargs.pop("headers", {})}
            try:
                response = await self.http.request(
                    headers=headers,
                    timeout=self.config.timeout if req.timeout is None else req.timeout,
                    **kwargs,
                )
            except httpx.TransportError as exc:
                error: MapSocketError = error_from_exception(exc)
                cause: Optional[BaseException] = exc
            else:
                if response.is_success:
                    return decode(response, req)
                error = error_from_response(response)
                cause = None
            delay = (
                retry_delay(attempt, error)
                if attempt < self.config.max_retries and _should_retry(error, req)
                else None
            )
            if delay is None:
                raise error from cause
            await self.sleep(delay)
            attempt += 1

    async def close(self) -> None:
        if self._owns_client:
            await self.http.aclose()
