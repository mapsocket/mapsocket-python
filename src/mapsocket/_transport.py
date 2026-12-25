from __future__ import annotations

import asyncio
import time
from typing import Any, Awaitable, Callable, Optional, TypeVar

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

T = TypeVar("T")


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

    def stream(self, req: Request, consume: Callable[[httpx.Response], T]) -> T:
        """Like :meth:`send`, for a binary response: ``consume`` reads the successful response's body as it arrives.

        Retries happen before a successful response starts; an error while ``consume`` reads the body is raised, not
        retried (part of it may already be written).
        """
        attempt = 0
        while True:
            kwargs = build_kwargs(self.config, req)
            headers = {**self.config.headers, **kwargs.pop("headers", {})}
            try:
                with self.http.stream(
                    headers=headers,
                    timeout=self.config.timeout if req.timeout is None else req.timeout,
                    **kwargs,
                ) as response:
                    if response.is_success:
                        try:
                            return consume(response)
                        except httpx.TransportError as exc:
                            raise error_from_exception(exc) from exc
                    response.read()
                    error = error_from_response(response)
                    cause: Optional[BaseException] = None
            except httpx.TransportError as exc:
                error = error_from_exception(exc)
                cause = exc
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

    async def stream(self, req: Request, consume: Callable[[httpx.Response], Awaitable[T]]) -> T:
        """See :meth:`SyncTransport.stream`."""
        attempt = 0
        while True:
            kwargs = build_kwargs(self.config, req)
            headers = {**self.config.headers, **kwargs.pop("headers", {})}
            try:
                async with self.http.stream(
                    headers=headers,
                    timeout=self.config.timeout if req.timeout is None else req.timeout,
                    **kwargs,
                ) as response:
                    if response.is_success:
                        try:
                            return await consume(response)
                        except httpx.TransportError as exc:
                            raise error_from_exception(exc) from exc
                    await response.aread()
                    error: MapSocketError = error_from_response(response)
                    cause: Optional[BaseException] = None
            except httpx.TransportError as exc:
                error = error_from_exception(exc)
                cause = exc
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
