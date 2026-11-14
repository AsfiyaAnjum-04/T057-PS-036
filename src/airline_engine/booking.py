from __future__ import annotations

from datetime import date
from .inventory import baggage_available_kg, choose_bucket
from .models import Flight, Passenger
from .pricing import baggage_charge, completed_age, money

SEAT_FEES = {"NONE": money("0"), "MIDDLE": money("0"), "WINDOW": money("350"), "AISLE": money("350"), "XL": money("1200")}
SEATS = set(SEAT_FEES)
MEALS = {"NONE", "VEG", "NONVEG"}


def parse_passengers(token: str, travel_date: date) -> list[Passenger]:
    passengers: list[Passenger] = []
    if not token.strip():
        raise ValueError("passenger list is empty")
    for index, raw in enumerate(token.split(";"), start=1):
        fields = raw.split("/")
        if len(fields) != 7:
            raise ValueError(f"passenger {index} must have seven slash-separated fields")
        declared, name, dob_text, bag_text, seat, meal, infant_text = [field.strip() for field in fields]
        declared = declared.upper()
        if declared not in {"ADT", "CHD", "INF"}:
            raise ValueError(f"passenger {index} has invalid type {declared!r}")
        if not name:
            raise ValueError(f"passenger {index} has no name")
        try:
            dob = date.fromisoformat(dob_text)
            bag_kg = int(bag_text)
        except ValueError as exc:
            raise ValueError(f"passenger {index} has an invalid date or baggage weight") from exc
        if bag_kg < 0:
            raise ValueError(f"passenger {index} prepaid baggage cannot be negative")
        seat, meal = seat.upper(), meal.upper()
        if seat not in SEATS:
            raise ValueError(f"passenger {index} has invalid seat {seat!r}")
        if meal not in MEALS:
            raise ValueError(f"passenger {index} has invalid meal {meal!r}")
        age = completed_age(dob, travel_date)
        if age < 0:
            raise ValueError(f"passenger {index} date of birth is after travel date")
        charged_type = "INF" if age < 2 else "CHD" if age < 12 else "ADT"
        if charged_type == "INF":
            if declared != "INF":
                raise ValueError(f"passenger {index} is under 2 and must be declared INF")
        elif declared == "INF":
            raise ValueError(f"passenger {index} is age 2 or older and cannot be declared INF")
        infant_of = int(infant_text) if infant_text else None
        if charged_type == "INF" and infant_of is None:
            raise ValueError(f"infant {index} requires INFANT_OF")
        if charged_type != "INF" and infant_of is not None:
            raise ValueError(f"non-infant passenger {index} cannot set INFANT_OF")
        passengers.append(Passenger(
            declared_type=declared,
            name=name,
            dob=dob,
            prepaid_bag_kg=bag_kg,
            seat=seat,
            meal=meal,
            infant_of=infant_of,
            charged_type=charged_type,
            baggage_fee=baggage_charge(bag_kg),
            seat_fee=SEAT_FEES[seat],
        ))
    validate_party(passengers)
    return passengers


def validate_party(passengers: list[Passenger]) -> None:
    adults_with_infants: set[int] = set()
    for index, passenger in enumerate(passengers, start=1):
        if passenger.charged_type == "INF":
            adult_index = passenger.infant_of
            if adult_index is None or adult_index < 1 or adult_index > len(passengers):
                raise ValueError(f"infant {index} references an invalid adult position")
            adult = passengers[adult_index - 1]
            if adult.charged_type != "ADT":
                raise ValueError(f"infant {index} must reference an adult passenger")
            if adult_index in adults_with_infants:
                raise ValueError(f"adult {adult_index} cannot accompany more than one infant")
            adults_with_infants.add(adult_index)


def prepare_addons(passengers: list[Passenger], flight: Flight) -> list[str]:
    """Refuse invalid add-ons individually while retaining the base booking."""
    reasons: list[str] = []
    adults_with_infants = {
        passenger.infant_of
        for passenger in passengers
        if passenger.charged_type == "INF" and passenger.infant_of is not None
    }
    bag_left = baggage_available_kg(flight)
    for index, passenger in enumerate(passengers, start=1):
        if passenger.prepaid_bag_kg > 30:
            reasons.append(f"passenger {index} prepaid baggage refused: maximum is 30 kg")
            passenger.prepaid_bag_kg = 0
        if passenger.charged_type == "INF":
            if passenger.prepaid_bag_kg:
                reasons.append(f"passenger {index} infant baggage refused")
                passenger.prepaid_bag_kg = 0
            if passenger.seat != "NONE":
                reasons.append(f"passenger {index} infant seat refused")
                passenger.seat = "NONE"
            passenger.seat_fee = money("0")
        elif passenger.charged_type == "CHD" and passenger.seat == "XL":
            reasons.append(f"passenger {index} child XL seat refused")
            passenger.seat = "NONE"
            passenger.seat_fee = money("0")
        elif index in adults_with_infants and passenger.seat == "XL":
            reasons.append(f"passenger {index} XL seat refused while travelling with an infant")
            passenger.seat = "NONE"
            passenger.seat_fee = money("0")

        if passenger.prepaid_bag_kg > bag_left:
            reasons.append(f"passenger {index} prepaid baggage refused: insufficient flight inventory")
            passenger.prepaid_bag_kg = 0
        else:
            bag_left -= passenger.prepaid_bag_kg
        passenger.baggage_fee = baggage_charge(passenger.prepaid_bag_kg)
    validate_party(passengers)
    return reasons


def seated_count(passengers: list[Passenger]) -> int:
    return sum(passenger.charged_type != "INF" for passenger in passengers)


def quote_bucket(flight: Flight, passengers: list[Passenger]) -> tuple[str, bool]:
    seats = seated_count(passengers)
    group = seats >= 9
    bucket = choose_bucket(flight, seats, group=group)
    if bucket is None:
        raise ValueError("no open fare bucket can hold the entire seated party")
    return bucket, group


