# PS-036 System Design

**Team T057** · Airline Fare, Seat Inventory and Change/Cancel Engine · Week 1 design

## Goal and boundaries

The program is a deterministic command-line simulator. It loads flight and fare-bucket CSVs, reads one command per line, mutates in-memory state in file order, and writes report CSVs. It uses local files only; the sample pack provides no expected-output oracle.

## Glossary

| Term | Meaning |
|---|---|
| Fare bucket | A fare class in the Y, M, K, L, T ladder. Y is highest priced and T lowest. |
| Authorization | Maximum seats that a revenue manager opens in one class. Zero closes it. |
| Nested availability | Seats currently sellable in a class after its limit, lower-class nesting deductions, and flight capacity are applied. |
| Seated passenger | Adult or child who occupies a seat. An infant is carried without a seat. |
| PNR | One booking record containing all passengers on the itinerary. |
| Hold | A 24-hour reservation of a quoted fare and inventory, available only when departure is more than seven days away. |
| Fare difference | Positive increase between old and new flight fare-and-tax totals. A decrease is not refunded. |
| Add-on | Prepaid baggage or a paid seat selection. Meals are stored selections without a price. |

## Architecture

```text
CLI / arguments
      |
      v
Data loader ----> Flight + fare-bucket state
                      |
Command stream --> Lifecycle engine --> Booking + pricing rules
                      |                   |
                      +---- Inventory -----+
                      |
                      v
                  CSV reporting
```

`cli.py` owns the interface and exit behavior. `data_loader.py` validates and constructs input models. `booking.py` parses passengers and checks party/add-on rules. `inventory.py` owns nested seat and baggage counters. `pricing.py` is the only money calculation module. `lifecycle.py` processes commands and PNR state transitions. `reporting.py` writes the evaluation schemas. `models.py` contains mutable domain records.

## Class diagram

```text
Engine 1 ---- * Flight 1 ---- 5 FareBucket
  |                |
  |                +---- capacity, baggage inventory
  +---- * PNR ---- * Passenger ---- 0..1 FareBreakdown
  +---- * Event
```

## PNR state diagram

```text
             BOOK
       +---------------> BOOKED ---- CHANGE ----> BOOKED
       |                    |  \                   |
       |                    |   \ CANCEL           +-- NO_SHOW --> NO_SHOW
       |                    v    v
       |                CANCELLED
       |
       +-- HOLD --> HELD -- TICKET --> BOOKED
                      | \
                      |  +-- expiry --> EXPIRED
                      +----- CANCEL --> CANCELLED

Invalid new booking --> REJECTED
```

## Rule register

The identifiers are used in the tests and Week 3 map.

| Rule | Requirement |
|---|---|
| BR-01 | Y/M/K/L/T are ordered; a sale or hold consumes its bucket and lower buckets, respects authorization and flight capacity. `SET_AUTH` can close or reopen classes. |
| BR-02 | Select the cheapest open class that can hold every seated passenger; never split a PNR across classes. |
| BR-03 | Classify age by completed years on departure: under 2 is infant, 2-11 child, 12+ adult. Enforce one infant per accompanying adult. |
| BR-04 | Use Decimal; charge Rs 236 airport fee per seated passenger, Rs 400 UDF except infants, 9% fuel, and 5% GST on discounted base plus fuel. |
| BR-05 | Include 15 kg; prepaid baggage costs Rs 1,500 per rounded-up 5 kg block through 30 kg. Inventory is flight-specific. |
| BR-06 | Window/aisle Rs 350, middle free, XL Rs 1,200; reject XL for children and adults accompanying infants. Preserve meals without a price. |
| BR-07 | Holds reserve the quoted fare/seats for 24 hours only if departure is strictly more than seven days away; groups cannot be held. |
| BR-08 | Change all passengers as one operation; reprice in one bucket; collect positive fare difference and per-person change fee only. Carry available add-ons; never refund add-ons on change. |
| BR-09 | Cancellation refund depends on time-to-departure; exact 72 hours is not more than 72 hours. No-shows can claim UDF within 365 days. |
| BR-10 | Refund baggage and seat add-ons only on cancellation more than 72 hours before departure. |
| BR-11 | Cancelled seats restore to their original class, or to the nearest open higher class if the sold class is closed. |
| BR-12 | Nine or more seated passengers require M or higher and receive 5% off base, including the child base. Groups cannot be held. |

## Money and timestamps

All timestamps are naive `YYYY-MM-DD HH:MM:SS` wall times in the sample pack's IST convention. All monetary values are `Decimal` and rounded to two places using `ROUND_HALF_UP`. Fuel and GST are calculated from the discounted base. The 5 kg baggage block is rounded upward; inventory tracks the exact requested kilograms.

## State invariants

- A booking or hold reserves every seated passenger in one fare class. Infants do not consume seat capacity.
- A hold is not a paid booking. Ticketing converts held units to sold units without a new quote.
- A failed booking or flight change does not leave partial seat or baggage reservations.
- A change releases the old itinerary only after the new itinerary has passed validation and pricing.
- A cancellation releases seat and baggage inventory; a no-show remains sold because the passenger has occupied the departure opportunity.

## Validation and failure behavior

Passenger tokens are validated before inventory mutation: type and age, date of birth, baggage range, seat and meal enums, infant reference, and adult-to-infant limit. Unknown flights, closed inventory, route changes, inactive PNRs, and late lifecycle operations produce a `REJECTED` PNR event when a PNR is identifiable. The engine continues with the next input line after a business-rule rejection.

## Known decision point

The source brief leaves the exact four-day change-fee boundary undecided. The behavior is isolated in `within_four_day_change_window()` and `PENDING_EXACTLY_FOUR_DAYS_IS_WITHIN_WINDOW`; the provisional runtime value is documented in `decision-log.md` and can be changed in one place.

