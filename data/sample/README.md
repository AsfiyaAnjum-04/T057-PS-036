# PS-036 – Airline Fare, Seat Inventory and Change/Cancel Engine — Sample Data Pack

Prepared by 10 SECONDS for Team T057.

## Files

| File | What it holds | Row count |
|---|---|---|
| `flights.csv` | 6 economy flights on 3 routes with capacity and add-on baggage inventory | 6 data rows |
| `fare_buckets.csv` | 5 nested buckets per flight (Y highest … T lowest) with authorised seats, seats already sold and base fare | 30 data rows |
| `commands.txt` | 45 booking commands (22 BOOK, 3 HOLD, 10 CHANGE, 8 CANCEL, 2 NO_SHOW) plus TICKET, SET_AUTH and print requests | 79 command lines (excluding comments) |

Row numbers quoted below are 1-based data-row numbers (the header is row 0). Line numbers for `commands.txt` are physical line numbers including comment lines.

## Column reference

Conventions: dates `YYYY-MM-DD`; timestamps `YYYY-MM-DD HH:MM:SS` (24h, IST, no timezone suffix); money in Rs as plain decimals with 2 places (no commas, no symbol); percentages as plain numbers (12.5 means 12.5%); booleans `true`/`false`; IDs uppercase with a fixed prefix. An empty cell means "not applicable" and only appears in columns whose notes say so.

### `flights.csv`

| Column | Type | Units / format | Allowed values | Notes |
|---|---|---|---|---|
| flight_id | string | FLT-nn | — | primary key |
| flight_no | string | — | — | — |
| origin | string | IATA | — | — |
| destination | string | IATA | — | one segment per flight |
| departure_ts | timestamp | — | — | all hold / change / cancel windows are measured to this |
| arrival_ts | timestamp | — | — | — |
| capacity | int | seats | — | — |
| baggage_inventory_kg | int | kg | — | add-on baggage the flight can still accept; 0 = none |

### `fare_buckets.csv`

| Column | Type | Units / format | Allowed values | Notes |
|---|---|---|---|---|
| flight_id | string | — | flights.csv | — |
| bucket | enum | — | Y, M, K, L, T | — |
| bucket_rank | int | — | 1-5 | 1 = Y (highest fare), 5 = T (lowest) |
| authorised_seats | int | seats | — | own authorised limit before nesting; changed by SET_AUTH |
| seats_sold_opening | int | seats | — | sold in this bucket before the command stream |
| base_fare | decimal | Rs | — | per adult, one way |

## Command file format

`commands.txt` holds one command per line in the form `COMMAND_NAME|arg1|arg2|...`. Commands must be processed strictly in file order. Lines starting with `#` are comments and blank lines are ignored. An empty argument (two adjacent `|`) means "not supplied". Every command used in this pack:

| Command | Arguments (in order) | Meaning |
|---|---|---|
| `BOOK` | `pnr|ts|flight_id|passengers` | Quote and book at the cheapest bucket that holds all seated passengers |
| `HOLD` | `pnr|ts|flight_id|passengers` | Hold for 24 h if departure is more than 7 days away (fare frozen, bucket decremented) |
| `TICKET` | `pnr|ts` | Convert a live hold to a booking |
| `CHANGE` | `pnr|ts|new_flight_id` | Move every passenger of the PNR to the new flight |
| `CANCEL` | `pnr|ts` | Cancel the whole PNR |
| `NO_SHOW` | `pnr|ts` | Mark the PNR as no-show after departure |
| `SET_AUTH` | `flight_id|bucket|authorised_seats|ts` | Revenue manager changes a bucket's authorised seats (0 = closed) |
| `PRINT_PNR` | `pnr` | Print the fare breakup and history of the PNR |
| `PRINT_AVAILABILITY` | `flight_id` | Print nested availability per bucket |

## Planted scenarios

Every edge case in the brief, mapped to the exact record where it occurs, followed by extra traps.

- **EC-01 Booking 3 seats when K has 2 left and L has 5**
  - FLT-01 opens with T sold out (20/20), L 40/45 sold (5 left) and K 78/80 sold (2 left): a 3-seat booking cannot fit in K under nesting -> all 3 seats priced in the next bucket that holds 3 — fare_buckets.csv row 3 (K); fare_buckets.csv row 4 (L); fare_buckets.csv row 5 (T); commands.txt line 3 (`BOOK|PNR001|2026-10-21 10:05:00|FLT-01|ADT/Chaitra Naik/1971-07-09/0/WINDOW/VEG/;ADT/Geetha Khan/1998-02-24/0/WINDOW/NONE/;ADT/Shruthi Menon/1967-11-23/5/AISLE/VEG/`)
- **EC-02 Child turning 12 on the travel date**
  - Passenger typed CHD with date of birth 2014-11-14 turns 12 on the travel date 2026-11-14 -> not a child (2–11), full adult base fare — commands.txt line 9 (`BOOK|PNR006|2026-10-24 19:40:00|FLT-03|ADT/Shivaraj Bhat/1981-06-15/0/AISLE/NONE/;ADT/Roopa Verma/1993-08-28/0/MIDDLE/NONVEG/;CHD/Rekha Agarwal/2014-11-14/0/WINDOW/VEG/`)
- **EC-03 Two infants with one adult**
  - One adult with two infants (both INFANT_OF 1) -> reject the PNR (max 1 infant per adult) — commands.txt line 14 (`BOOK|PNR009|2026-10-26 08:15:00|FLT-02|ADT/Fathima Agarwal/1988-09-17/0/MIDDLE/NONE/;INF/Lokesh Reddy/2025-12-17/0/NONE/NONE/1;INF/Rohit Singh/2025-07-16/0/NONE/NONE/1`)
- **EC-04 Hold placed exactly 7 days before departure**
  - HOLD at 2026-11-03 14:15:00, exactly 7 days before FLT-05 departs (2026-11-10 14:15:00) -> not 'more than 7 days away', hold refused — commands.txt line 40 (`HOLD|PNR025|2026-11-03 14:15:00|FLT-05|ADT/Sandeep Jain/1972-02-21/0/AISLE/NONVEG/;ADT/Pavithra Kulkarni/2000-05-18/0/NONE/NONVEG/`)
- **EC-05 Cancellation at exactly 72 hours before departure**
  - CANCEL at 2026-11-09 20:05:00 = exactly 72 h before FLT-06 departs -> NOT 'more than 72 hours': only taxes and fees refunded, add-ons not refunded — commands.txt line 4 (`BOOK|PNR002|2026-10-22 13:00:00|FLT-06|ADT/Swathi Rao/1976-05-01/10/WINDOW/NONE/;CHD/Abhishek Jain/2023-09-16/0/AISLE/VEG/`); commands.txt line 45 (`CANCEL|PNR002|2026-11-09 20:05:00`)
- **EC-06 Fare difference exactly zero on change**
  - FLT-03 and FLT-04 both have T and L sold out and identical fares; a 1-seat PNR booked in K (4200) changes to FLT-04 where K is still the cheapest open bucket -> fare difference 0, change fee only — commands.txt line 5 (`BOOK|PNR003|2026-10-23 11:30:00|FLT-03|ADT/Ravi Bhat/1989-08-17/0/MIDDLE/NONVEG/`); commands.txt line 43 (`CHANGE|PNR003|2026-11-06 09:00:00|FLT-04`)
- **EC-07 Cancelled seat whose bucket was closed after sale**
  - PNR sold in L on FLT-02 (T sold out), revenue manager closes L (authorised 0) on 2026-10-29, PNR cancelled 2026-10-30 -> seats return to the lowest open bucket above L — commands.txt line 18 (`BOOK|PNR013|2026-10-27 17:20:00|FLT-02|ADT/Pavithra Chowdhury/1960-05-11/0/AISLE/NONE/;ADT/Manjula Bhat/1990-05-15/0/MIDDLE/NONVEG/`); commands.txt line 21 (`SET_AUTH|FLT-02|L|0|2026-10-29 09:00:00`); commands.txt line 26 (`CANCEL|PNR013|2026-10-30 12:00:00`)
- **EC-08 Add-on baggage of 30 kg followed by a change to a flight with no baggage inventory**
  - Passenger prepays the 30 kg maximum (6 x 5 kg) on FLT-06, then changes to FLT-05 whose baggage_inventory_kg is 0 -> baggage forfeited, not refunded; XL seat carries if available — commands.txt line 12 (`BOOK|PNR007|2026-10-25 21:10:00|FLT-06|ADT/Kavya Yadav/1975-08-12/30/XL/NONE/`); commands.txt line 36 (`CHANGE|PNR007|2026-11-02 10:00:00|FLT-05`); flights.csv row 5 (FLT-05)
- **Extra traps (not in the brief, but realistic):**
  - Group of exactly 9 seats on FLT-01 -> must be priced in M or higher with 5% off base fare — commands.txt line 20 (`BOOK|PNR015|2026-10-28 15:00:00|FLT-01|ADT/Sumanth Setty/1984-03-15/0/MIDDLE/NONE/;ADT/Rajesh Verma/1992-02-20/0/MIDDLE/NONE/;ADT/Imran Reddy/1992-05-22/0/WINDOW/NONE/;ADT/Deepak Chowdhury/1995-10-25/0/AISLE/NONE/;ADT/Sandeep Verma/1966-10-23/0/NONE/VEG/;ADT/Mahesh Chowdhury/1968-03-26/0/NONE/VEG/;ADT/Rekha Acharya/1967-09-26/0/MIDDLE/NONVEG/;ADT/Suresh Kulkarni/1962-01-27/0/WINDOW/VEG/;ADT/Arjun Khan/1988-06-22/0/WINDOW/NONVEG/`)
  - Group of 10 (8 adults + 2 children) on FLT-04 -> M or higher, 5% group discount applied to the child's 75% base fare too — commands.txt line 24 (`BOOK|PNR017|2026-10-30 10:45:00|FLT-04|ADT/Shilpa Nair/1989-08-19/0/NONE/NONE/;ADT/Mohammed Khan/1971-07-20/0/WINDOW/NONVEG/;ADT/Nikhil Bhat/1962-09-13/0/MIDDLE/NONE/;ADT/Rahul Yadav/1992-01-15/0/MIDDLE/NONVEG/;ADT/Manoj Yadav/1991-04-26/0/NONE/NONE/;ADT/Nikhil Setty/1969-07-09/0/AISLE/NONVEG/;ADT/Ganesh Hegde/1969-06-06/0/WINDOW/NONVEG/;ADT/Sudha Murthy/1984-05-15/0/MIDDLE/VEG/;CHD/Bhavana Nair/2020-02-28/0/MIDDLE/NONE/;CHD/Vikram Jain/2023-11-11/0/AISLE/NONE/`)
  - Child requesting an extra-legroom (XL) seat and an adult prepaying 35 kg (> 30 kg) -> both add-ons refused — commands.txt line 29 (`BOOK|PNR018|2026-10-31 12:00:00|FLT-04|ADT/Harish Setty/1968-06-18/0/NONE/NONE/;CHD/Imran Bhat/2020-09-25/0/XL/NONE/;ADT/Fathima Shetty/2000-09-05/35/MIDDLE/VEG/`)
  - Adult travelling with an infant requests an XL seat -> refused; infant pays Rs 1,500 flat, no seat, no baggage, no UDF — commands.txt line 32 (`BOOK|PNR021|2026-11-01 09:20:00|FLT-02|ADT/Mahesh Kumar/1964-11-02/0/XL/VEG/;INF/Abhishek Yadav/2025-02-17/0/NONE/NONE/1`)
  - HOLD on FLT-01 ticketed after 23 h 59 min 59 s -> frozen fare honoured — commands.txt line 22 (`HOLD|PNR016|2026-10-29 11:00:00|FLT-01|ADT/Divya Verma/1962-05-11/0/MIDDLE/VEG/;ADT/Kavya Sharma/1984-05-14/0/MIDDLE/NONE/`); commands.txt line 25 (`TICKET|PNR016|2026-10-30 10:59:59`)
  - HOLD on FLT-02 not ticketed within 24 h; TICKET arrives 1 s after expiry -> rejected, seat already restored to its bucket — commands.txt line 30 (`HOLD|PNR019|2026-10-31 16:00:00|FLT-02|ADT/Prakash Sharma/1977-02-04/0/NONE/VEG/`); commands.txt line 33 (`TICKET|PNR019|2026-11-01 16:00:01`)
  - CHANGE 2 days before departure -> Rs 3,500 per adult, child pays 50% of the change fee; prepaid baggage carries over (not refunded) — commands.txt line 8 (`BOOK|PNR005|2026-10-24 09:00:00|FLT-03|ADT/Sudha Menon/1996-11-21/5/NONE/NONE/;CHD/Nandini Singh/2019-10-15/0/AISLE/NONE/`); commands.txt line 48 (`CHANGE|PNR005|2026-11-12 08:00:00|FLT-04`)
  - NO_SHOW on FLT-05 -> nothing refunded except the user development fee — commands.txt line 15 (`BOOK|PNR010|2026-10-26 18:00:00|FLT-05|ADT/Madhuri Khan/2001-05-13/0/WINDOW/VEG/;ADT/Sumanth Bhat/1985-01-10/0/WINDOW/VEG/`); commands.txt line 46 (`NO_SHOW|PNR010|2026-11-10 14:16:00`)
  - CANCEL 90 minutes before departure (within 2 hours) -> only the user development fee is refundable — commands.txt line 17 (`BOOK|PNR012|2026-10-27 07:30:00|FLT-04|ADT/Santosh Prabhu/1984-06-19/0/MIDDLE/VEG/`); commands.txt line 50 (`CANCEL|PNR012|2026-11-15 08:00:00`)

## What is NOT in this pack

Expected outputs are not provided for this set. Validate your engine with your own test suite against the rules in your brief (BR-01 … BR-nn). A separate hidden input set with the same schema will be used at final evaluation; outputs are compared field-for-field, so follow the column formats above exactly in your own output.

## Output format expected at evaluation

Produce these CSV files (header row, same conventions as above, rows sorted as stated). Where the brief is silent on a format detail the choice below is binding for evaluation.

### `pnr_fares.csv`

One row per passenger per PRINT_PNR (current state of the PNR).

Columns, in order: `pnr`, `pax_no`, `pax_type_charged`, `flight_id`, `bucket`, `base_fare_charged`, `group_discount`, `fuel_charge`, `airport_fee`, `udf`, `gst`, `baggage_fee`, `seat_fee`, `total_paid`, `status`

### `pnr_events.csv`

One row per processed command touching a PNR, in command order.

Columns, in order: `pnr`, `ts`, `command`, `result`, `change_fee`, `fare_difference`, `refund_amount`, `forfeited_amount`, `udf_refund`, `reason`

### `availability.csv`

One row per bucket per PRINT_AVAILABILITY.

Columns, in order: `flight_id`, `bucket`, `authorised_seats`, `sold`, `held`, `nested_availability`

Binding choices: passenger age is completed years on the departure date; `status` is BOOKED, HELD, EXPIRED, CANCELLED, NO_SHOW or REJECTED; `result` is OK or REJECTED; meals are carried on the PNR but the brief gives them no price; a CHANGE re-prices at the new flight's cheapest bucket that holds all seated passengers.
