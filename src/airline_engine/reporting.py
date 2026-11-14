from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .models import Event
from .pricing import money_text

FARE_FIELDS = [
    "pnr", "pax_no", "pax_type_charged", "flight_id", "bucket", "base_fare_charged",
    "group_discount", "fuel_charge", "airport_fee", "udf", "gst", "baggage_fee",
    "seat_fee", "total_paid", "status",
]
EVENT_FIELDS = [
    "pnr", "ts", "command", "result", "change_fee", "fare_difference", "refund_amount",
    "forfeited_amount", "udf_refund", "reason",
]
AVAILABILITY_FIELDS = [
    "flight_id", "bucket", "authorised_seats", "sold", "held", "nested_availability",
]


@dataclass
class FareReportRow:
    pnr: str
    pax_no: int
    pax_type_charged: str
    flight_id: str
    bucket: str
    base_fare_charged: Decimal
    group_discount: Decimal
    fuel_charge: Decimal
    airport_fee: Decimal
    udf: Decimal
    gst: Decimal
    baggage_fee: Decimal
    seat_fee: Decimal
    total_paid: Decimal
    status: str

    def as_dict(self) -> dict[str, str | int]:
        result = {key: getattr(self, key) for key in FARE_FIELDS}
        for field in FARE_FIELDS[5:14]:
            result[field] = money_text(result[field])
        return result


class ReportWriter:
    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir

    def write(self, fare_rows: list[FareReportRow], events: list[Event], availability_rows: list[dict[str, str | int]]) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._write_csv(self.output_dir / "pnr_fares.csv", FARE_FIELDS, [r.as_dict() for r in fare_rows])
        event_rows = []
        for event in events:
            event_rows.append({
                "pnr": event.pnr,
                "ts": event.ts,
                "command": event.command,
                "result": event.result,
                "change_fee": money_text(event.change_fee),
                "fare_difference": money_text(event.fare_difference),
                "refund_amount": money_text(event.refund_amount),
                "forfeited_amount": money_text(event.forfeited_amount),
                "udf_refund": money_text(event.udf_refund),
                "reason": event.reason,
            })
        self._write_csv(self.output_dir / "pnr_events.csv", EVENT_FIELDS, event_rows)
        self._write_csv(self.output_dir / "availability.csv", AVAILABILITY_FIELDS, availability_rows)

    @staticmethod
    def _write_csv(path: Path, fields: list[str], rows: list[dict[str, str | int]]) -> None:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

