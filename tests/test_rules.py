from datetime import timedelta
from decimal import Decimal

import pytest

from airline_engine.booking import parse_passengers, prepare_addons, quote_bucket
from airline_engine.inventory import choose_bucket, nested_availability, reserve_seats
from airline_engine.lifecycle import Engine
from airline_engine.models import BUCKETS
from airline_engine.pricing import calculate_fare, completed_age


def passenger(type_, name="A Person", dob="1990-01-01", bag=0, seat="MIDDLE", meal="NONE", infant_of=""):
    return f"{type_}/{name}/{dob}/{bag}/{seat}/{meal}/{infant_of}"


def one_passenger_engine(flight_factory, *, departure="2026-12-20 12:00:00", fare=10000, baggage=100):
    fares = {bucket: fare for bucket in BUCKETS}
    flight = flight_factory(departure=departure, fares=fares, baggage=baggage)
    return Engine({flight.flight_id: flight})


def test_nested_availability_and_authorization(flight_factory):
    flight = flight_factory(capacity=300)
    before = {b: nested_availability(flight, b) for b in BUCKETS}
    reserve_seats(flight, "K", 2)
    assert nested_availability(flight, "K") == before["K"] - 2
    assert nested_availability(flight, "L") == before["L"] - 2
    assert nested_availability(flight, "T") == before["T"] - 2
    assert nested_availability(flight, "Y") == before["Y"]
    flight.buckets["L"].authorised_seats = 0
    assert nested_availability(flight, "L") == 0


def test_capacity_blocks_overbooking(flight_factory):
    flight = flight_factory(capacity=2, opening={"Y": 1, "M": 1, "K": 0, "L": 0, "T": 0})
    assert choose_bucket(flight, 1) is None


def test_commands_are_processed_in_file_order(flight_factory):
    authorized = {"Y": 0, "M": 0, "K": 0, "L": 0, "T": 1}
    flight = flight_factory(capacity=1, authorized=authorized)
    engine = Engine({"F1": flight})
    # The first line has the later timestamp. It still receives the last seat.
    engine.process_line(f"BOOK|FIRST|2026-11-02 12:00:00|F1|{passenger('ADT')}")
    engine.process_line(f"BOOK|SECOND|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    assert engine.pnrs["FIRST"].status == "BOOKED"
    assert engine.pnrs["SECOND"].status == "REJECTED"


def test_whole_party_moves_to_next_bucket_that_fits(flight_factory):
    auth = {"Y": 100, "M": 80, "K": 80, "L": 45, "T": 20}
    opening = {"Y": 0, "M": 0, "K": 78, "L": 40, "T": 20}
    flight = flight_factory(capacity=180, authorized=auth, opening=opening)
    for bucket in BUCKETS:
        if bucket not in {"K", "L"}:
            flight.buckets[bucket].authorised_seats = flight.buckets[bucket].seats_sold_opening
    assert nested_availability(flight, "K") == 2
    assert nested_availability(flight, "L") == 5
    passengers = parse_passengers(";".join(passenger("ADT", f"P{i}") for i in range(3)), flight.departure_ts.date())
    bucket, group = quote_bucket(flight, passengers)
    assert bucket == "L"
    assert not group


def test_age_boundaries_and_flat_infant(flight_factory):
    assert completed_age(__import__("datetime").date(2014, 11, 14), __import__("datetime").date(2026, 11, 14)) == 12
    travel = __import__("datetime").date(2026, 11, 14)
    passengers = parse_passengers(";".join([
        passenger("CHD", "Just twelve", "2014-11-14"),
        passenger("CHD", "Still eleven", "2014-11-15"),
        passenger("INF", "Infant", "2025-11-15", 0, "NONE", "NONE", "1"),
    ]), travel)
    assert [p.charged_type for p in passengers] == ["ADT", "CHD", "INF"]
    assert completed_age(__import__("datetime").date(2024, 11, 14), travel) == 2
    assert completed_age(__import__("datetime").date(2024, 11, 15), travel) == 1
    fare = calculate_fare(passengers[2], Decimal("10000"), group=False, has_seat=False)
    assert fare.total == Decimal("1500.00")
    assert fare.udf == fare.airport_fee == fare.fuel_charge == fare.gst == Decimal("0.00")


def test_one_infant_per_adult():
    tokens = [
        passenger("ADT", "Adult", seat="MIDDLE"),
        passenger("INF", "Baby 1", "2025-01-01", 0, "NONE", "NONE", "1"),
        passenger("INF", "Baby 2", "2025-02-01", 0, "NONE", "NONE", "1"),
    ]
    with pytest.raises(ValueError, match="more than one infant"):
        parse_passengers(";".join(tokens), __import__("datetime").date(2026, 12, 20))


def test_decimal_fare_components_and_rounding(flight_factory):
    flight = flight_factory()
    p = parse_passengers(passenger("ADT"), flight.departure_ts.date())[0]
    fare = calculate_fare(p, Decimal("10000"), group=False, has_seat=True)
    assert (fare.base_fare_charged, fare.fuel_charge, fare.airport_fee, fare.udf, fare.gst) == (
        Decimal("10000.00"), Decimal("900.00"), Decimal("236.00"), Decimal("400.00"), Decimal("545.00")
    )
    assert fare.total == Decimal("12081.00")


def test_baggage_limit_and_inventory(flight_factory):
    flight = flight_factory(baggage=4)
    engine = Engine({flight.flight_id: flight})
    engine.process_line(f"BOOK|P1|2026-11-01 00:00:00|F1|{passenger('ADT', bag=5)}")
    assert engine.pnrs["P1"].status == "BOOKED"
    assert engine.pnrs["P1"].passengers[0].prepaid_bag_kg == 0
    assert flight.baggage_sold_kg == 0
    engine = Engine({flight.flight_id: flight})
    engine.process_line(f"BOOK|P2|2026-11-01 00:00:00|F1|{passenger('ADT', bag=35)}")
    assert engine.pnrs["P2"].status == "BOOKED"
    assert engine.pnrs["P2"].passengers[0].prepaid_bag_kg == 0


def test_baggage_fee_uses_five_kg_blocks(flight_factory):
    flight = flight_factory()
    p = parse_passengers(passenger("ADT", bag=6), flight.departure_ts.date())[0]
    assert p.baggage_fee == Decimal("3000.00")


def test_seat_restrictions_and_meal_is_not_priced(flight_factory):
    travel = __import__("datetime").date(2026, 12, 20)
    flight = flight_factory()
    child = parse_passengers(passenger("CHD", dob="2020-01-01", seat="XL"), travel)
    notes = prepare_addons(child, flight)
    assert child[0].seat == "NONE"
    assert any("child XL seat refused" in note for note in notes)
    party = parse_passengers(";".join([
        passenger("ADT", "Adult", seat="XL"),
        passenger("INF", "Baby", "2025-01-01", 0, "NONE", "NONE", "1"),
    ]), travel)
    notes = prepare_addons(party, flight)
    assert party[0].seat == "NONE"
    assert any("travelling with an infant" in note for note in notes)
    infant_fare = calculate_fare(party[1], Decimal("10000"), group=False, has_seat=False)
    assert infant_fare.total == Decimal("1500.00")
    p = parse_passengers(passenger("ADT", meal="VEG"), flight.departure_ts.date())[0]
    fare = calculate_fare(p, Decimal("10000"), group=False, has_seat=True)
    assert p.meal == "VEG"
    assert fare.total == Decimal("12081.00")


def test_hold_boundaries_ticket_and_expiry(flight_factory):
    engine = one_passenger_engine(flight_factory)
    engine.process_line(f"HOLD|H1|2026-12-13 12:00:00|F1|{passenger('ADT')}")
    assert engine.pnrs["H1"].status == "REJECTED"  # exactly seven days
    engine = one_passenger_engine(flight_factory)
    engine.process_line(f"HOLD|H2|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    assert engine.pnrs["H2"].status == "HELD"
    engine.process_line("TICKET|H2|2026-11-02 12:00:00")
    assert engine.pnrs["H2"].status == "BOOKED"  # exact expiry accepted
    engine = one_passenger_engine(flight_factory)
    engine.process_line(f"HOLD|H3|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("TICKET|H3|2026-11-02 12:00:01")
    assert engine.pnrs["H3"].status == "EXPIRED"
    assert engine.events[-1].result == "REJECTED"


def test_group_requires_m_or_y_and_discount_includes_child(flight_factory):
    flight = flight_factory()
    tokens = [passenger("ADT", f"Adult{i}") for i in range(8)] + [passenger("CHD", "Child", "2020-01-01")]
    passengers = parse_passengers(";".join(tokens), flight.departure_ts.date())
    bucket, group = quote_bucket(flight, passengers)
    assert group and bucket == "M"
    fares = [calculate_fare(p, flight.buckets[bucket].base_fare, group=group, has_seat=True) for p in passengers]
    assert fares[-1].base_fare_charged == Decimal("6000.00")
    assert fares[-1].group_discount == Decimal("300.00")


def test_group_cannot_be_held(flight_factory):
    flight = flight_factory()
    engine = Engine({flight.flight_id: flight})
    tokens = ";".join(passenger("ADT", f"A{i}") for i in range(9))
    engine.process_line(f"HOLD|G1|2026-11-01 12:00:00|F1|{tokens}")
    assert engine.pnrs["G1"].status == "REJECTED"


def test_change_zero_difference_and_change_fee(flight_factory):
    old = flight_factory("F1", departure="2026-12-20 12:00:00")
    new = flight_factory("F2", departure="2026-12-21 12:00:00", route=("BLR", "DEL"))
    engine = Engine({"F1": old, "F2": new})
    engine.process_line(f"BOOK|C1|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("CHANGE|C1|2026-12-16 12:00:00|F2")
    event = engine.events[-1]
    assert event.result == "OK"
    assert event.fare_difference == Decimal("0.00")
    assert event.change_fee == Decimal("3500.00")
    assert engine.pnrs["C1"].flight_id == "F2"


def test_change_child_pays_half_fee(flight_factory):
    old = flight_factory("F1", departure="2026-12-20 12:00:00")
    new = flight_factory("F2", departure="2026-12-21 12:00:00")
    engine = Engine({"F1": old, "F2": new})
    party = ";".join([passenger("ADT", "Parent"), passenger("CHD", "Child", "2020-01-01")])
    engine.process_line(f"BOOK|C3|2026-11-01 12:00:00|F1|{party}")
    engine.process_line("CHANGE|C3|2026-12-18 12:00:00|F2")
    assert engine.events[-1].change_fee == Decimal("5250.00")


def test_change_never_refunds_lower_fare(flight_factory):
    old = flight_factory("F1", fares={b: 10000 for b in BUCKETS})
    new = flight_factory("F2", fares={b: 8000 for b in BUCKETS})
    engine = Engine({"F1": old, "F2": new})
    engine.process_line(f"BOOK|C2|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("CHANGE|C2|2026-11-02 12:00:00|F2")
    assert engine.events[-1].fare_difference == Decimal("0.00")


def test_cancel_exact_72_hours_and_inside_two_hours(flight_factory):
    flight = flight_factory(departure="2026-12-20 12:00:00", fares={b: 10000 for b in BUCKETS})
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|X1|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("CANCEL|X1|2026-12-17 12:00:00")
    assert engine.events[-1].refund_amount == Decimal("2081.00")
    assert engine.events[-1].udf_refund == Decimal("400.00")
    assert engine.pnrs["X1"].status == "CANCELLED"
    flight = flight_factory(departure="2026-12-20 12:00:00", fares={b: 10000 for b in BUCKETS})
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|X2|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("CANCEL|X2|2026-12-20 10:00:00")
    assert engine.events[-1].udf_refund == Decimal("400.00")
    assert engine.events[-1].refund_amount == Decimal("400.00")


def test_addons_refund_only_beyond_72_hours(flight_factory):
    flight = flight_factory(departure="2026-12-20 12:00:00", fares={b: 10000 for b in BUCKETS})
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|A1|2026-11-01 12:00:00|F1|{passenger('ADT', bag=5, seat='WINDOW')}")
    expected_addons = Decimal("1500.00") + Decimal("350.00")
    engine.process_line("CANCEL|A1|2026-12-17 11:59:59")
    assert engine.events[-1].refund_amount == Decimal("8581.00") + expected_addons
    flight = flight_factory(departure="2026-12-20 12:00:00", fares={b: 10000 for b in BUCKETS})
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|A2|2026-11-01 12:00:00|F1|{passenger('ADT', bag=5, seat='WINDOW')}")
    engine.process_line("CANCEL|A2|2026-12-17 12:00:00")
    assert engine.events[-1].refund_amount == Decimal("2081.00")


def test_change_forfeits_unavailable_baggage(flight_factory):
    old = flight_factory("F1", departure="2026-12-20 12:00:00", baggage=100, fares={b: 10000 for b in BUCKETS})
    new = flight_factory("F2", departure="2026-12-21 12:00:00", baggage=0, fares={b: 10000 for b in BUCKETS})
    engine = Engine({"F1": old, "F2": new})
    engine.process_line(f"BOOK|B1|2026-11-01 12:00:00|F1|{passenger('ADT', bag=30)}")
    engine.process_line("CHANGE|B1|2026-11-02 12:00:00|F2")
    assert engine.events[-1].forfeited_amount == Decimal("9000.00")
    assert engine.pnrs["B1"].passengers[0].prepaid_bag_kg == 0
    assert old.baggage_sold_kg == 0
    assert new.baggage_sold_kg == 0


def test_cancel_closed_bucket_reallocates_upward(flight_factory):
    auth = {"Y": 100, "M": 80, "K": 60, "L": 1, "T": 20}
    opening = {"Y": 0, "M": 0, "K": 0, "L": 0, "T": 20}
    flight = flight_factory(authorized=auth, opening=opening)
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|R1|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    assert engine.pnrs["R1"].bucket == "L"
    k_before = nested_availability(flight, "K")
    engine.process_line("SET_AUTH|F1|L|0|2026-11-02 12:00:00")
    engine.process_line("CANCEL|R1|2026-11-03 12:00:00")
    assert nested_availability(flight, "K") == k_before + 1


def test_no_show_udf_only_and_claim_window(flight_factory):
    flight = flight_factory(departure="2026-12-20 12:00:00", fares={b: 10000 for b in BUCKETS})
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|N1|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("NO_SHOW|N1|2026-12-20 12:00:01")
    assert engine.events[-1].refund_amount == Decimal("400.00")
    assert engine.events[-1].udf_refund == Decimal("400.00")
    assert engine.pnrs["N1"].status == "NO_SHOW"
    flight = flight_factory(departure="2026-12-20 12:00:00", fares={b: 10000 for b in BUCKETS})
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|N2|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("NO_SHOW|N2|2027-12-21 12:00:00")
    assert engine.events[-1].refund_amount == Decimal("0.00")
    assert engine.events[-1].reason == "UDF claim window expired"


def test_reports_have_exact_headers_and_rows(flight_factory, tmp_path):
    flight = flight_factory()
    engine = Engine({"F1": flight})
    engine.process_line(f"BOOK|P1|2026-11-01 12:00:00|F1|{passenger('ADT')}")
    engine.process_line("PRINT_PNR|P1")
    engine.process_line("PRINT_AVAILABILITY|F1")
    engine.write_reports(tmp_path)
    import csv
    with (tmp_path / "pnr_fares.csv").open() as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["pnr", "pax_no", "pax_type_charged", "flight_id", "bucket", "base_fare_charged", "group_discount", "fuel_charge", "airport_fee", "udf", "gst", "baggage_fee", "seat_fee", "total_paid", "status"]
        assert next(reader)["status"] == "BOOKED"
    with (tmp_path / "availability.csv").open() as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["flight_id", "bucket", "authorised_seats", "sold", "held", "nested_availability"]
        assert len(list(reader)) == 5
    with (tmp_path / "pnr_events.csv").open() as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["pnr", "ts", "command", "result", "change_fee", "fare_difference", "refund_amount", "forfeited_amount", "udf_refund", "reason"]
        assert next(reader)["result"] == "OK"

