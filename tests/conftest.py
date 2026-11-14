from datetime import datetime
from decimal import Decimal

import pytest

from airline_engine.models import BUCKETS, FareBucket, Flight


@pytest.fixture
def flight_factory():
    def make(
        flight_id="F1",
        departure="2026-12-20 12:00:00",
        capacity=100,
        baggage=100,
        authorized=None,
        opening=None,
        fares=None,
        route=("BLR", "DEL"),
    ):
        authorized = authorized or {"Y": 100, "M": 80, "K": 60, "L": 40, "T": 20}
        opening = opening or {bucket: 0 for bucket in BUCKETS}
        fares = fares or {"Y": 10000, "M": 8000, "K": 6000, "L": 4500, "T": 3000}
        flight = Flight(
            flight_id=flight_id,
            flight_no=f"NS-{flight_id}",
            origin=route[0],
            destination=route[1],
            departure_ts=datetime.strptime(departure, "%Y-%m-%d %H:%M:%S"),
            arrival_ts=datetime.strptime(departure, "%Y-%m-%d %H:%M:%S"),
            capacity=capacity,
            baggage_inventory_kg=baggage,
        )
        for index, bucket in enumerate(BUCKETS, start=1):
            flight.buckets[bucket] = FareBucket(
                flight_id=flight_id,
                bucket=bucket,
                rank=index,
                authorised_seats=authorized[bucket],
                seats_sold_opening=opening[bucket],
                base_fare=Decimal(str(fares[bucket])),
            )
        return flight
    return make

