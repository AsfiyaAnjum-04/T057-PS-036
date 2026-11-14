# Week 2 – Core flows

## Booking flow

1. Read one command and timestamp; preserve file order and reject time regressions.
2. Load the target flight and classify passengers using completed age on its departure date.
3. Validate infant accompaniment, baggage, and seat requests before reserving anything.
4. Choose one bucket able to hold the whole seated party, then compute each fare with `Decimal`.
5. Commit seat and baggage reservations and store the PNR, or write a single rejected event without partial inventory changes.

## Ticketing and reporting flow

`HOLD` stores a fare quote and reserves the chosen seat class for 24 hours. `TICKET` within the hold window converts held units to sold units without repricing. Lifecycle commands append event rows in command order. `PRINT_PNR` snapshots passenger rows; `PRINT_AVAILABILITY` snapshots all five classes for that flight.

## Sample data

The unchanged input pack is under `data/sample/`. Run the full stream with the Quick start command in the repository README. The sample pack contains no expected-output answer key; the implementation is checked against the written rules and its own edge-focused tests.

