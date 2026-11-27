# T057-PS-036: Airline Fare, Seat Inventory and Change/Cancel Engine

A Python 3.10+ command-line simulator for the Team T057 PS-036 brief. It reads the supplied CSV inputs and a pipe-delimited command stream in order, then writes the three evaluation CSVs.

## Quick start

From this directory, run:

```console
python -m airline_engine --flights data/sample/flights.csv --fare-buckets data/sample/fare_buckets.csv --commands data/sample/commands.txt --output-dir output
```

For an editable source checkout, install the package first with `python -m pip install -e ".[test]"`. Without installation, set `PYTHONPATH=src` (PowerShell: `$env:PYTHONPATH="src"`) before running the command above. Run tests with `python -m pytest`.

All paths can be changed with the four CLI options shown above. The program has no database, GUI, web interface, or network dependency. Input timestamps are naive IST wall times as specified in the sample pack.

## Outputs

The output directory receives `pnr_fares.csv`, `pnr_events.csv`, and `availability.csv`. Fare rows are emitted when `PRINT_PNR` is processed, event rows are emitted for timestamped PNR lifecycle commands, and availability rows are emitted when `PRINT_AVAILABILITY` is processed. The sample run writes reports under `output/`.

Money uses `Decimal`; each percentage-derived amount is rounded to paise using `ROUND_HALF_UP`. Prepaid baggage is charged in rounded-up 5 kg blocks at Rs 1,500 per block; its inventory consumption remains the requested kilogram amount.

## Implemented rules

- Bucket order is Y, M, K, L, T. Each subsequent sale/hold consumes its own bucket and the nested availability of lower buckets. The cheapest bucket able to hold the whole seated party is selected. Opening sold counts are treated as per-bucket opening counts; new sales and holds apply nested deductions.
- Children are classified by completed age on the departure date: ages 2 through 11 pay 75% of the adult base; age 12 and above pay adult base. Under-2 passengers pay Rs 1,500 flat and consume no seat, baggage, or UDF. Each infant must reference a distinct accompanying adult.
- Fuel is 9% of discounted base fare. GST is 5% of discounted base plus fuel. Airport fee is Rs 236 per seated passenger per segment, and UDF is Rs 400 except for infants. Window/aisle seats cost Rs 350, middle seats are free, XL costs Rs 1,200. Meals are stored without charge.
- A 24-hour hold requires departure strictly more than seven days away. A hold reserves seats and requested baggage; ticketing at the exact expiry timestamp is accepted, and ticketing after it is rejected.
- Changes are atomic: all seated passengers move together, the new flight is repriced, lower fare differences are not refunded, and the change fee is charged per passenger (children pay half, infants pay none). Existing add-ons carry if capacity permits; otherwise they are forfeited. The exact four-day boundary is intentionally pending; see `docs/decision-log.md`.
- More than 72 hours before departure, cancellation refunds base fare less Rs 3,500 (floor zero), applicable taxes/fees, and eligible add-ons. At exactly 72 hours and through the two-hour boundary, only the defined tax/fee components are refunded; within two hours and for no-shows, only UDF is refundable. No-show UDF claims are limited to 365 days after departure.
- Cancelled inventory returns to its original open bucket. If that bucket is closed, it is credited to the nearest open bucket above it.
- Parties of nine or more seated passengers must use Y or M and receive a 5% base discount, including on the child's reduced base fare.

The supplied passenger token has no airport-baggage quantity or purchase command. Therefore the Rs 550/kg airport baggage fee cannot be calculated from this input schema; prepaid requests above 30 kg are refused as specified in the sample trap. This input limitation is recorded in `docs/decision-log.md`.

## Input formats

The unchanged sample data and binding format reference are in `data/sample/`. Passenger tokens are separated by semicolons and use `TYPE/NAME/DOB/PREPAID_BAG_KG/SEAT/MEAL/INFANT_OF`. Supported commands and output schemas are documented in the sample README.

Invalid lifecycle commands are recorded as `REJECTED`; a rejected booking/change does not partially reserve or release inventory. An invalid seat or baggage add-on is refused on its own, explained in the event reason, and does not prevent an otherwise valid booking. Rejected PNRs have an event row and no passenger fare rows.

## Design and decisions

See `docs/week1-design.md`, `docs/week2-core-flows.md`, `docs/week3-rules-and-tests.md`, `docs/week4-final-submission.md`, and `docs/decision-log.md`. `docs/design.md` is the editable source for `docs/design.pdf`. Install the PDF extra with `python -m pip install ".[pdf]"`, then regenerate the PDF with `python scripts/build_design_pdf.py`.

The sample pack has no expected-output answer key. `docs/test-report.md` lists only checks actually run for this delivery; its results are not a claim of exact agreement with an absent answer key.

## Project Demonstration Video

This video demonstrates the Airline Fare, Seat Inventory and Change/Cancel Engine. It covers the input files, execution of the command-line application, generated output reports, and selected edge-case scenarios.

[Click here to watch the project demonstration](https://drive.google.com/file/d/1K_d4BeH5xxzviJK-8EAXF_ruIkT059zB/view?usp=sharing)
