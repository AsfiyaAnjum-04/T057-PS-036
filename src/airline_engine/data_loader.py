from __future__ import annotations

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .models import BUCKETS, FareBucket, Flight

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def parse_ts(value: str) -> datetime:
    return datetime.strptime(value.strip(), TIMESTAMP_FORMAT)


def load_flights(flights_path: Path, buckets_path: Path) -> dict[str, Flight]:
    flights: dict[str, Flight] = {}
    with flights_path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            flight_id = row["flight_id"].strip()
            if flight_id in flights:
                raise ValueError(f"duplicate flight_id {flight_id}")
            flights[flight_id] = Flight(
                flight_id=flight_id,
                flight_no=row["flight_no"].strip(),
                origin=row["origin"].strip(),
                destination=row["destination"].strip(),
                departure_ts=parse_ts(row["departure_ts"]),
                arrival_ts=parse_ts(row["arrival_ts"]),
                capacity=int(row["capacity"]),
                baggage_inventory_kg=int(row["baggage_inventory_kg"]),
            )
    with buckets_path.open(newline="", encoding="utf-8-sig") as handle:
        seen: set[tuple[str, str]] = set()
        for row in csv.DictReader(handle):
            flight_id = row["flight_id"].strip()
            bucket = row["bucket"].strip().upper()
            if flight_id not in flights or bucket not in BUCKETS:
                raise ValueError(f"invalid fare bucket row: {flight_id}/{bucket}")
            key = (flight_id, bucket)
            if key in seen:
                raise ValueError(f"duplicate fare bucket {flight_id}/{bucket}")
            seen.add(key)
            rank = int(row["bucket_rank"])
            if rank != BUCKETS.index(bucket) + 1:
                raise ValueError(f"incorrect bucket rank for {flight_id}/{bucket}")
            flights[flight_id].buckets[bucket] = FareBucket(
                flight_id=flight_id,
                bucket=bucket,
                rank=rank,
                authorised_seats=int(row["authorised_seats"]),
                seats_sold_opening=int(row["seats_sold_opening"]),
                base_fare=Decimal(row["base_fare"]),
            )
    for flight in flights.values():
        if set(flight.buckets) != set(BUCKETS):
            raise ValueError(f"flight {flight.flight_id} must define all five fare buckets")
        if sum(b.seats_sold_opening for b in flight.buckets.values()) > flight.capacity:
            raise ValueError(f"opening sales exceed capacity on {flight.flight_id}")
    return flights

