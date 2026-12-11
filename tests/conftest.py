from __future__ import annotations

from typing import AsyncIterator, Iterator, List

import pytest
import respx

from mapsocket import AsyncMapSocket, MapSocket

KEY = "sk_live_example"
BASE = "https://api.mapsocket.com/v1"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def mock() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


@pytest.fixture
def sleeps() -> List[float]:
    return []


@pytest.fixture
def client(sleeps: List[float]) -> Iterator[MapSocket]:
    c = MapSocket(secret_key=KEY)
    c._transport.sleep = sleeps.append  # no real waiting; record the delays
    yield c
    c.close()


@pytest.fixture
async def aclient(sleeps: List[float]) -> AsyncIterator[AsyncMapSocket]:
    c = AsyncMapSocket(secret_key=KEY)

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    c._transport.sleep = fake_sleep
    yield c
    await c.close()
