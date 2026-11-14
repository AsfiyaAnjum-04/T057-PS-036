from __future__ import annotations

import csv
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from .booking import parse_passengers, prepare_addons, quote_bucket, seated_count, validate_party
from .data_loader import parse_ts
from .inventory import (
    choose_bucket,
    held_in_bucket,
    nested_availability,
    release_seats,
    reserve_seats,
    sold_in_bucket,
)
from .models import BUCKETS, Event, FareBreakdown, Flight, PNR, Passenger, ZERO
from .pricing import calculate_fare, completed_age, money
from .reporting import FareReportRow, ReportWriter

HOLD_DURATION = timedelta(hours=24)
HOLD_MINIMUM_NOTICE = timedelta(days=7)
NO_SHOW_CLAIM_WINDOW = timedelta(days=365)
FOUR_DAYS = timedelta(days=4)

# PENDING: the assignment does not define whether exactly four days gets the
# near-departure fee. This provisional flag keeps that single decision visible.
PENDING_EXACTLY_FOUR_DAYS_IS_WITHIN_WINDOW = True


def within_four_day_change_window(departure: datetime, changed_at: datetime) -> bool:
    """Return fee tier; exact four-day behavior is controlled by the PENDING flag."""
    remaining = departure - changed_at
    if remaining < FOUR_DAYS:
        return True
    if remaining > FOUR_DAYS:
        return False
    return PENDING_EXACTLY_FOUR_DAYS_IS_WITHIN_WINDOW


class Engine:
    def __init__(self, flights: dict[str, Flight]) -> None:
        self.flights = flights
        self.pnrs: dict[str, PNR] = {}
        self.events: list[Event] = []
        self.fare_rows: list[FareReportRow] = []
        self.availability_rows: list[dict[str, str | int]] = []
        self.last_timestamp: datetime | None = None

    def process_file(self, commands_path: Path) -> None:
        with commands_path.open(encoding="utf-8-sig") as handle:
            for physical_line, raw in enumerate(handle, start=1):
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                self.process_line(line, physical_line=physical_line)

    def process_line(self, line: str, *, physical_line: int = 0) -> None:
        fields = line.split("|")
        command = fields[0].strip().upper()
        try:
            if command in {"BOOK", "HOLD"}:
                if len(fields) != 5:
                    raise ValueError(f"{command} expects four arguments")
                pnr, ts_text, flight_id, passenger_text = fields[1:]
                ts = parse_ts(ts_text)
                self._before_timestamped_command(ts)
                self._book(pnr.strip(), ts, flight_id.strip(), passenger_text, hold=command == "HOLD")
            elif command == "TICKET":
                if len(fields) != 3:
                    raise ValueError("TICKET expects two arguments")
                pnr, ts_text = fields[1:]
                ts = parse_ts(ts_text)
                self._before_timestamped_command(ts)
                self._ticket(pnr.strip(), ts)
            elif command == "CHANGE":
                if len(fields) != 4:
                    raise ValueError("CHANGE expects three arguments")
                pnr, ts_text, new_flight = fields[1:]
                ts = parse_ts(ts_text)
                self._before_timestamped_command(ts)
                self._change(pnr.strip(), ts, new_flight.strip())
            elif command in {"CANCEL", "NO_SHOW"}:
                if len(fields) != 3:
                    raise ValueError(f"{command} expects two arguments")
                pnr, ts_text = fields[1:]
                ts = parse_ts(ts_text)
                self._before_timestamped_command(ts)
                if command == "CANCEL":
                    self._cancel(pnr.strip(), ts)
                else:
                    self._no_show(pnr.strip(), ts)
            elif command == "SET_AUTH":
                if len(fields) != 5:
                    raise ValueError("SET_AUTH expects four arguments")
                flight_id, bucket, authorized_text, ts_text = fields[1:]
                ts = parse_ts(ts_text)
                self._before_timestamped_command(ts)
                self._set_auth(flight_id.strip(), bucket.strip().upper(), int(authorized_text), ts)
            elif command == "PRINT_PNR":
                if len(fields) != 2:
                    raise ValueError("PRINT_PNR expects one argument")
                self._print_pnr(fields[1].strip())
            elif command == "PRINT_AVAILABILITY":
                if len(fields) != 2:
                    raise ValueError("PRINT_AVAILABILITY expects one argument")
                self._print_availability(fields[1].strip())
            else:
                raise ValueError(f"unknown command {command!r}")
        except Exception as exc:
            # A syntactically identifiable PNR command still receives a rejected
            # event row; SET_AUTH and report errors have no PNR to record.
            if command in {"BOOK", "HOLD", "TICKET", "CHANGE", "CANCEL", "NO_SHOW"} and len(fields) > 1:
                pnr = fields[1].strip()
                ts_text = fields[2].strip() if len(fields) > 2 else ""
                self._event(pnr, ts_text, command, result="REJECTED", reason=str(exc))
            else:
                raise ValueError(f"commands.txt line {physical_line}: {exc}") from exc

    def _before_timestamped_command(self, ts: datetime) -> None:
        # File order is authoritative. Do not sort or reject commands merely
        # because their supplied timestamps are not monotonic.
        self.last_timestamp = ts
        self._expire_holds(ts)

    def _expire_holds(self, now: datetime) -> None:
        for pnr in self.pnrs.values():
            if pnr.status != "HELD" or pnr.held_until is None or now <= pnr.held_until:
                continue
            flight = self.flights[pnr.flight_id]
            release_seats(flight, pnr.bucket, seated_count(pnr.passengers), held=True)
            flight.baggage_held_kg -= sum(p.prepaid_bag_kg for p in pnr.passengers)
            pnr.status = "EXPIRED"

    def _book(self, pnr_id: str, ts: datetime, flight_id: str, passenger_text: str, *, hold: bool) -> None:
        command = "HOLD" if hold else "BOOK"
        if pnr_id in self.pnrs:
            self._event(pnr_id, self._ts(ts), command, result="REJECTED", reason="PNR already exists")
            return
        try:
            if flight_id not in self.flights:
                raise ValueError(f"unknown flight {flight_id}")
            flight = self.flights[flight_id]
            if ts >= flight.departure_ts:
                raise ValueError("cannot book after departure")
            if hold and flight.departure_ts - ts <= HOLD_MINIMUM_NOTICE:
                raise ValueError("hold requires departure more than seven days away")
            passengers = parse_passengers(passenger_text, flight.departure_ts.date())
            addon_reasons = prepare_addons(passengers, flight)
            bucket, group = quote_bucket(flight, passengers)
            if hold and group:
                raise ValueError("group bookings cannot be held")
            fare_rows = self._calculate_passenger_fares(passengers, flight, bucket, group)
            reserve_seats(flight, bucket, seated_count(passengers), hold=hold)
            baggage_kg = sum(p.prepaid_bag_kg for p in passengers)
            if hold:
                flight.baggage_held_kg += baggage_kg
            else:
                flight.baggage_sold_kg += baggage_kg
            for passenger, fare in zip(passengers, fare_rows):
                passenger.fare = fare
                passenger.amount_paid = ZERO if hold else fare.total
            pnr = PNR(
                pnr=pnr_id,
                flight_id=flight_id,
                bucket=bucket,
                passengers=passengers,
                status="HELD" if hold else "BOOKED",
                created_ts=ts,
                held_until=ts + HOLD_DURATION if hold else None,
                initial_quote=list(fare_rows),
                group_booking=group,
            )
            self.pnrs[pnr_id] = pnr
            self._event(pnr_id, self._ts(ts), command, reason="; ".join(addon_reasons))
        except ValueError as exc:
            self.pnrs[pnr_id] = PNR(pnr_id, flight_id, "", [], "REJECTED", ts)
            self._event(pnr_id, self._ts(ts), command, result="REJECTED", reason=str(exc))

    def _ticket(self, pnr_id: str, ts: datetime) -> None:
        pnr = self.pnrs.get(pnr_id)
        if pnr is None or pnr.status != "HELD":
            self._event(pnr_id, self._ts(ts), "TICKET", result="REJECTED", reason="PNR has no live hold")
            return
        if pnr.held_until is not None and ts > pnr.held_until:
            # Expiry is usually handled before dispatch. This guard documents and
            # preserves the inclusive exact-expiry boundary.
            self._expire_one_hold(pnr)
            self._event(pnr_id, self._ts(ts), "TICKET", result="REJECTED", reason="hold expired")
            return
        flight = self.flights[pnr.flight_id]
        count = seated_count(pnr.passengers)
        flight.buckets[pnr.bucket].held_stream -= count
        flight.buckets[pnr.bucket].sold_stream += count
        bag_kg = sum(p.prepaid_bag_kg for p in pnr.passengers)
        flight.baggage_held_kg -= bag_kg
        flight.baggage_sold_kg += bag_kg
        pnr.status = "BOOKED"
        pnr.held_until = None
        for passenger in pnr.passengers:
            passenger.amount_paid = passenger.fare.total if passenger.fare else ZERO
        self._event(pnr_id, self._ts(ts), "TICKET")

    def _expire_one_hold(self, pnr: PNR) -> None:
        flight = self.flights[pnr.flight_id]
        release_seats(flight, pnr.bucket, seated_count(pnr.passengers), held=True)
        flight.baggage_held_kg -= sum(p.prepaid_bag_kg for p in pnr.passengers)
        pnr.status = "EXPIRED"

    def _set_auth(self, flight_id: str, bucket: str, authorized: int, ts: datetime) -> None:
        if flight_id not in self.flights:
            raise ValueError(f"unknown flight {flight_id}")
        if bucket not in BUCKETS:
            raise ValueError(f"invalid bucket {bucket!r}")
        if authorized < 0:
            raise ValueError("authorised seats cannot be negative")
        self.flights[flight_id].buckets[bucket].authorised_seats = authorized

    def _reclassify_for_date(self, passengers: list[Passenger], travel_date) -> list[Passenger]:
        updated: list[Passenger] = []
        for passenger in passengers:
            copy = replace(passenger)
            age = completed_age(copy.dob, travel_date)
            copy.charged_type = "INF" if age < 2 else "CHD" if age < 12 else "ADT"
            if copy.charged_type != "INF":
                copy.infant_of = None
            updated.append(copy)
        validate_party(updated)
        return updated

    def _change(self, pnr_id: str, ts: datetime, new_flight_id: str) -> None:
        pnr = self.pnrs.get(pnr_id)
        if pnr is None or pnr.status != "BOOKED":
            self._event(pnr_id, self._ts(ts), "CHANGE", result="REJECTED", reason="PNR is not an active booking")
            return
        old_flight = self.flights[pnr.flight_id]
        if ts >= old_flight.departure_ts:
            self._event(pnr_id, self._ts(ts), "CHANGE", result="REJECTED", reason="cannot change after departure")
            return
        if new_flight_id not in self.flights:
            self._event(pnr_id, self._ts(ts), "CHANGE", result="REJECTED", reason=f"unknown flight {new_flight_id}")
            return
        new_flight = self.flights[new_flight_id]
        if new_flight_id == pnr.flight_id:
            self._event(pnr_id, self._ts(ts), "CHANGE", result="REJECTED", reason="new flight is the current flight")
            return
        if ts >= new_flight.departure_ts:
            self._event(pnr_id, self._ts(ts), "CHANGE", result="REJECTED", reason="cannot change to a flight after departure")
            return
        if (old_flight.origin, old_flight.destination) != (new_flight.origin, new_flight.destination):
            self._event(pnr_id, self._ts(ts), "CHANGE", result="REJECTED", reason="new flight must use the same route")
            return
        try:
            passengers = self._reclassify_for_date(pnr.passengers, new_flight.departure_ts.date())
            addon_notes = prepare_addons(passengers, new_flight)
            old_addon_total = sum((p.baggage_fee + p.seat_fee for p in pnr.passengers), ZERO)
            new_addon_total = sum((p.baggage_fee + p.seat_fee for p in passengers), ZERO)
            addon_dropped = max(ZERO, money(old_addon_total - new_addon_total))
            new_bucket, group = quote_bucket(new_flight, passengers)
            new_fares = self._calculate_passenger_fares(passengers, new_flight, new_bucket, group)
            old_fare_total = sum((p.fare.fare_and_taxes for p in pnr.passengers if p.fare), ZERO)
            new_fare_total = sum((f.fare_and_taxes for f in new_fares), ZERO)
            fare_difference = max(ZERO, money(new_fare_total - old_fare_total))
            close_window = within_four_day_change_window(old_flight.departure_ts, ts)
            adult_fee = money("3500" if close_window else "3000")
            change_fee = ZERO
            for passenger in passengers:
                if passenger.charged_type == "ADT":
                    change_fee += adult_fee
                elif passenger.charged_type == "CHD":
                    change_fee += money(adult_fee / Decimal("2"))
            event = Event(pnr_id, self._ts(ts), "CHANGE", change_fee=money(change_fee),
                          fare_difference=fare_difference, forfeited_amount=money(addon_dropped),
                          reason="; ".join(addon_notes))

            # New flight has been prevalidated and is independent of the old one.
            # Release then reserve only after every fare/add-on calculation succeeds.
            old_count = seated_count(pnr.passengers)
            old_bag_kg = sum(p.prepaid_bag_kg for p in pnr.passengers)
            release_seats(old_flight, pnr.bucket, old_count)
            old_flight.baggage_sold_kg -= old_bag_kg
            reserve_seats(new_flight, new_bucket, seated_count(passengers))
            new_flight.baggage_sold_kg += sum(p.prepaid_bag_kg for p in passengers)
            allocated_fare_difference = ZERO
            for index, (passenger, fare) in enumerate(zip(passengers, new_fares)):
                previous = pnr.passengers[index]
                passenger.fare = fare
                if index == len(passengers) - 1:
                    fare_share = money(fare_difference - allocated_fare_difference)
                elif fare_difference and new_fare_total:
                    fare_share = money(fare_difference * fare.fare_and_taxes / new_fare_total)
                    allocated_fare_difference += fare_share
                else:
                    fare_share = ZERO
                if passenger.charged_type == "ADT":
                    own_change_fee = adult_fee
                elif passenger.charged_type == "CHD":
                    own_change_fee = money(adult_fee / Decimal("2"))
                else:
                    own_change_fee = ZERO
                passenger.amount_paid = money(previous.amount_paid + fare_share + own_change_fee)
                passenger.amount_refunded = previous.amount_refunded
            pnr.flight_id = new_flight_id
            pnr.bucket = new_bucket
            pnr.passengers = passengers
            pnr.group_booking = group
            self.events.append(event)
        except ValueError as exc:
            self._event(pnr_id, self._ts(ts), "CHANGE", result="REJECTED", reason=str(exc))

    def _cancel(self, pnr_id: str, ts: datetime) -> None:
        pnr = self.pnrs.get(pnr_id)
        if pnr is None or pnr.status not in {"BOOKED", "HELD"}:
            self._event(pnr_id, self._ts(ts), "CANCEL", result="REJECTED", reason="PNR is not active")
            return
        flight = self.flights[pnr.flight_id]
        remaining = flight.departure_ts - ts
        if remaining < timedelta(0):
            self._event(pnr_id, self._ts(ts), "CANCEL", result="REJECTED", reason="cancel after departure; use NO_SHOW")
            return
        refund = ZERO
        forfeited = ZERO
        udf_refund = ZERO
        if pnr.status == "HELD":
            release_seats(flight, pnr.bucket, seated_count(pnr.passengers), held=True)
            flight.baggage_held_kg -= sum(p.prepaid_bag_kg for p in pnr.passengers)
        else:
            for passenger in pnr.passengers:
                fare = passenger.fare or FareBreakdown(ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO)
                if remaining > timedelta(hours=72):
                    refundable_base = max(ZERO, fare.base_fare_charged - fare.group_discount - money("3500"))
                    per_person = refundable_base + fare.fuel_charge + fare.airport_fee + fare.udf + fare.gst
                    per_person += fare.baggage_fee + fare.seat_fee
                elif remaining > timedelta(hours=2):
                    per_person = fare.fuel_charge + fare.airport_fee + fare.udf + fare.gst
                else:
                    per_person = fare.udf
                available_paid = max(ZERO, passenger.amount_paid - passenger.amount_refunded)
                per_person = min(money(per_person), available_paid)
                refund += per_person
                udf_refund += min(fare.udf, per_person)
                passenger.amount_refunded += per_person
                forfeited += max(ZERO, passenger.amount_paid - passenger.amount_refunded)
            release_seats(flight, pnr.bucket, seated_count(pnr.passengers))
            flight.baggage_sold_kg -= sum(p.prepaid_bag_kg for p in pnr.passengers)
        pnr.status = "CANCELLED"
        self._event(pnr_id, self._ts(ts), "CANCEL", refund_amount=money(refund),
                    forfeited_amount=money(forfeited), udf_refund=money(udf_refund))

    def _no_show(self, pnr_id: str, ts: datetime) -> None:
        pnr = self.pnrs.get(pnr_id)
        if pnr is None or pnr.status != "BOOKED":
            self._event(pnr_id, self._ts(ts), "NO_SHOW", result="REJECTED", reason="PNR is not an active booking")
            return
        flight = self.flights[pnr.flight_id]
        elapsed = ts - flight.departure_ts
        if elapsed < timedelta(0):
            self._event(pnr_id, self._ts(ts), "NO_SHOW", result="REJECTED", reason="NO_SHOW must occur at or after departure")
            return
        refund = ZERO
        forfeited = ZERO
        for passenger in pnr.passengers:
            fare = passenger.fare
            if fare is None:
                continue
            udf = fare.udf if elapsed <= NO_SHOW_CLAIM_WINDOW else ZERO
            paid_left = max(ZERO, passenger.amount_paid - passenger.amount_refunded)
            udf = min(udf, paid_left)
            passenger.amount_refunded += udf
            refund += udf
            forfeited += max(ZERO, passenger.amount_paid - passenger.amount_refunded)
        pnr.status = "NO_SHOW"
        self._event(pnr_id, self._ts(ts), "NO_SHOW", refund_amount=money(refund),
                    forfeited_amount=money(forfeited), udf_refund=money(refund),
                    reason="UDF claim window expired" if elapsed > NO_SHOW_CLAIM_WINDOW else "")

    def _calculate_passenger_fares(self, passengers: list[Passenger], flight: Flight, bucket: str, group: bool) -> list[FareBreakdown]:
        base = flight.buckets[bucket].base_fare
        return [calculate_fare(p, base, group=group, has_seat=p.charged_type != "INF") for p in passengers]

    def _print_pnr(self, pnr_id: str) -> None:
        pnr = self.pnrs.get(pnr_id)
        if pnr is None:
            return
        for pax_no, passenger in enumerate(pnr.passengers, start=1):
            fare = passenger.fare
            if fare is None:
                continue
            self.fare_rows.append(FareReportRow(
                pnr=pnr_id,
                pax_no=pax_no,
                pax_type_charged=passenger.charged_type,
                flight_id=pnr.flight_id,
                bucket=pnr.bucket,
                base_fare_charged=fare.base_fare_charged,
                group_discount=fare.group_discount,
                fuel_charge=fare.fuel_charge,
                airport_fee=fare.airport_fee,
                udf=fare.udf,
                gst=fare.gst,
                baggage_fee=fare.baggage_fee,
                seat_fee=fare.seat_fee,
                total_paid=fare.total,
                status=pnr.status,
            ))

    def _print_availability(self, flight_id: str) -> None:
        if flight_id not in self.flights:
            return
        flight = self.flights[flight_id]
        for bucket in BUCKETS:
            item = flight.buckets[bucket]
            self.availability_rows.append({
                "flight_id": flight_id,
                "bucket": bucket,
                "authorised_seats": item.authorised_seats,
                "sold": sold_in_bucket(flight, bucket),
                "held": held_in_bucket(flight, bucket),
                "nested_availability": nested_availability(flight, bucket),
            })

    def _event(self, pnr: str, ts: str, command: str, *, result: str = "OK", change_fee: Decimal = ZERO,
               fare_difference: Decimal = ZERO, refund_amount: Decimal = ZERO,
               forfeited_amount: Decimal = ZERO, udf_refund: Decimal = ZERO, reason: str = "") -> None:
        self.events.append(Event(pnr, ts, command, result, money(change_fee), money(fare_difference),
                                 money(refund_amount), money(forfeited_amount), money(udf_refund), reason))

    @staticmethod
    def _ts(ts: datetime) -> str:
        return ts.strftime("%Y-%m-%d %H:%M:%S")

    def write_reports(self, output_dir: Path) -> None:
        ReportWriter(output_dir).write(self.fare_rows, self.events, self.availability_rows)

