"""The async client: same calls, awaited. Track several users concurrently."""

import asyncio

from mapsocket import AsyncMapSocket


async def main() -> None:
    async with AsyncMapSocket() as client:  # reads MAPSOCKET_SECRET_KEY
        fixes = [("driver-1", 38.7101, -9.1405), ("driver-2", 41.1496, -8.6110)]
        results = await asyncio.gather(
            *(client.track(user_id=u, latitude=lat, longitude=lng) for u, lat, lng in fixes)
        )
        for (user_id, _, _), result in zip(fixes, results, strict=True):
            print(user_id, [e["type"] for e in result.get("events", [])])


if __name__ == "__main__":
    asyncio.run(main())
