from __future__ import annotations

from .models import BUCKETS, Flight


def total_occupied(flight: Flight) -> int:
    return sum(b.seats_sold_opening + b.sold_stream + b.held_stream for b in flight.buckets.values())


def sold_in_bucket(flight: Flight, bucket: str) -> int:
    item = flight.buckets[bucket]
    return item.seats_sold_opening + item.sold_stream


def held_in_bucket(flight: Flight, bucket: str) -> int:
    return flight.buckets[bucket].held_stream


def nested_availability(flight: Flight, bucket: str) -> int:
    """Return sellable seats after opening class limits and command-stream nesting.

    Opening counts are class-specific. New sales/holds in a bucket consume that
    bucket and every lower-priced class. Cancelled sales from a closed class are
    redirected with release credits and phantom deductions, preserving capacity.
    """
    target = flight.buckets[bucket]
    rank = target.rank
    stream_demand = sum(
        b.sold_stream + b.held_stream + b.phantom_stream
        for b in flight.buckets.values() if b.rank <= rank
    )
    released = sum(
        b.release_credit for b in flight.buckets.values() if b.rank <= rank
    )
    class_limit = target.authorised_seats - target.seats_sold_opening - stream_demand + released
    capacity_left = flight.capacity - total_occupied(flight)
    return max(0, min(class_limit, capacity_left))


def choose_bucket(flight: Flight, seated_count: int, *, group: bool = False) -> str | None:
    if seated_count < 0 or seated_count > flight.capacity - total_occupied(flight):
        return None
    # Fare order is descending index for normal sales; groups may use Y or M only.
    allowed = ("Y", "M") if group else BUCKETS
    for bucket in reversed(allowed):
        if nested_availability(flight, bucket) >= seated_count:
            return bucket
    return None


def reserve_seats(flight: Flight, bucket: str, count: int, *, hold: bool = False) -> None:
    if nested_availability(flight, bucket) < count:
        raise ValueError("insufficient nested seat availability")
    item = flight.buckets[bucket]
    if hold:
        item.held_stream += count
    else:
        item.sold_stream += count


def release_seats(flight: Flight, bucket: str, count: int, *, held: bool = False) -> str:
    """Release seats and return their final bucket allocation.

    Open classes restore their original inventory. If the sold/held bucket is
    closed, the freed seats are reallocated to the nearest open bucket above it.
    """
    item = flight.buckets[bucket]
    field = "held_stream" if held else "sold_stream"
    current = getattr(item, field)
    if current < count:
        raise ValueError(f"cannot release {count} seats from {bucket}")
    setattr(item, field, current - count)
    if item.authorised_seats > 0:
        return bucket
    eligible = [b for b in BUCKETS if flight.buckets[b].rank < item.rank and flight.buckets[b].authorised_seats > 0]
    if not eligible:
        return ""
    destination = max(eligible, key=lambda b: flight.buckets[b].rank)
    item.phantom_stream += count
    flight.buckets[destination].release_credit += count
    return destination


def baggage_available_kg(flight: Flight) -> int:
    return max(0, flight.baggage_inventory_kg - flight.baggage_sold_kg - flight.baggage_held_kg)

