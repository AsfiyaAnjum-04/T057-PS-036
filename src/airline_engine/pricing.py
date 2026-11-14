from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from .models import FareBreakdown, Passenger

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value: Decimal | int | str) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def money_text(value: Decimal | int | str) -> str:
    return f"{money(value):.2f}"


def completed_age(dob: date, on_date: date) -> int:
    return on_date.year - dob.year - ((on_date.month, on_date.day) < (dob.month, dob.day))


def baggage_charge(kg: int) -> Decimal:
    return money(Decimal((kg + 4) // 5) * Decimal("1500")) if kg else ZERO


def calculate_fare(passenger: Passenger, adult_base: Decimal, *, group: bool, has_seat: bool) -> FareBreakdown:
    if passenger.charged_type == "INF":
        flat = money("1500")
        return FareBreakdown(flat, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, flat)
    ratio = Decimal("0.75") if passenger.charged_type == "CHD" else Decimal("1")
    base = money(adult_base * ratio)
    discount = money(base * Decimal("0.05")) if group else ZERO
    discounted_base = base - discount
    fuel = money(discounted_base * Decimal("0.09"))
    airport = money("236") if has_seat else ZERO
    udf = money("400")
    gst = money((discounted_base + fuel) * Decimal("0.05"))
    baggage = baggage_charge(passenger.prepaid_bag_kg)
    seat = passenger.seat_fee
    total = money(discounted_base + fuel + airport + udf + gst + baggage + seat)
    return FareBreakdown(base, discount, fuel, airport, udf, gst, baggage, seat, total)

