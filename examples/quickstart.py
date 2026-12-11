"""Track a location and read what MapSocket knows about the user.

MAPSOCKET_SECRET_KEY=sk_live_example python examples/quickstart.py
"""

from mapsocket import MapSocket, MapSocketError


def main() -> None:
    with MapSocket() as client:  # reads MAPSOCKET_SECRET_KEY
        # A circular geofence around a store (PUT: safe to run again).
        client.geofences.upsert(
            "store",
            "lisbon-baixa",
            type="circle",
            center=(38.7101, -9.1405),
            radius=150,
            description="Baixa store",
        )

        try:
            result = client.track(user_id="driver-42", latitude=38.7102, longitude=-9.1404, accuracy=10)
        except MapSocketError as err:
            print(f"Tracking failed: {err.status} {err.code}: {err.message}")
            return

        for event in result.get("events", []):
            print("event:", event["type"], (event.get("geofence") or {}).get("externalId"))
        print("inside:", [g["externalId"] for g in result.get("geofences", [])])

        context = client.context(38.7102, -9.1404)
        country = context.get("country")
        print("country:", country["name"] if country else None)


if __name__ == "__main__":
    main()
