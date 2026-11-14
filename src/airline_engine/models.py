from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, date
from decimal import Decimal

BUCKETS = ("Y", "M", "K", "L", "T")
ZERO = Decimal("0.00")


@dataclass
class FareBucket:
    flight_id: str
    bucket: str
    rank: int
    authorised_seats: int
    seats_sold_opening: int
    base_fare: Decimal
    sold_stream: int = 0
    held_stream: int = 0
    phantom_stream: int = 0
    release_credit: int = 0


@dataclass
class Flight:
    flight_id: str
    flight_no: str
    origin: str
    destination: str
    departure_ts: datetime
    arrival_ts: datetime
    capacity: int
    baggage_inventory_kg: int
    buckets: dict[str, FareBucket] = field(default_factory=dict)
    baggage_sold_kg: int = 0
    baggage_held_kg: int = 0


@dataclass
class Passenger:
    declared_type: str
    name: str
    dob: date
    prepaid_bag_kg: int
    seat: str
    meal: str
    infant_of: int | None
    charged_type: str = ""
    baggage_fee: Decimal = ZERO
    seat_fee: Decimal = ZERO
    fare: FareBreakdown | None = None
    amount_paid: Decimal = ZERO
    amount_refunded: Decimal = ZERO


@dataclass
class FareBreakdown:
    base_fare_charged: Decimal
    group_discount: Decimal
    fuel_charge: Decimal
    airport_fee: Decimal
    udf: Decimal
    gst: Decimal
    baggage_fee: Decimal
    seat_fee: Decimal
    total: Decimal

    @property
    def fare_and_taxes(self) -> Decimal:
        return (
            self.base_fare_charged - self.group_discount + self.fuel_charge
            + self.airport_fee + self.udf + self.gst
        )


@dataclass
class PNR:
    pnr: str
    flight_id: str
    bucket: str
    passengers: list[Passenger]
    status: str
    created_ts: datetime
    held_until: datetime | None = None
    initial_quote: list[FareBreakdown] = field(default_factory=list)
    group_booking: bool = False


@dataclass
class Event:
    pnr: str
    ts: str
    command: str
    result: str = "OK"
    change_fee: Decimal = ZERO
    fare_difference: Decimal = ZERO
    refund_amount: Decimal = ZERO
    forfeited_amount: Decimal = ZERO
    udf_refund: Decimal = ZERO
    reason: str = ""

