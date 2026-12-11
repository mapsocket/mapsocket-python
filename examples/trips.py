"""Start a delivery trip to a store geofence, then complete it."""

from datetime import datetime, timedelta, timezone

from mapsocket import MapSocket


def main() -> None:
    with MapSocket() as client:
        started = client.trips.create(
            external_id="order-1001",
            user_id="driver-42",
            destination_geofence_tag="store",
            destination_geofence_external_id="lisbon-baixa",
            approaching_threshold=5,
            scheduled_arrival_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        print("trip:", started["trip"]["id"], started["trip"]["status"])

        # ... the driver's app sends locations with client.track(); MapSocket updates ETA and status ...

        done = client.trips.update("order-1001", status="completed")
        print("now:", done["trip"]["status"])


if __name__ == "__main__":
    main()
