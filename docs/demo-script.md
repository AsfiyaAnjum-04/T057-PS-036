# Five-minute demo script

## 0:00–0:40 — Start

Introduce the project as a file-driven airline fare and lifecycle engine. Show the CLI command in the repository README and the unchanged sample data directory.

## 0:40–1:40 — Fare ladder and nested inventory

Open `inventory.py` and explain that a whole seated party shares one bucket. Use the FLT-01 opening state from the sample README: K has two seats while L has five, so a three-seat party cannot split across K and L.

## 1:40–2:35 — Fare construction

Open `pricing.py`. Walk through age classification, child base reduction, fuel, airport fee, UDF, GST, and `Decimal` rounding. Mention that meal choice is retained but has no price.

## 2:35–3:35 — Holds and changes

Show the PNR state diagram and lifecycle code. Explain 24-hour expiry, atomic flight change, positive-only fare difference, add-on carry/forfeit, and the pending exact-four-day fee boundary.

## 3:35–4:30 — Cancellations and outputs

Show the three report headers and explain the exact-72-hour and within-two-hour cancellation rules. Note that the sample set has no answer key.

## 4:30–5:00 — Live code change

Change `PENDING_EXACTLY_FOUR_DAYS_IS_WITHIN_WINDOW` and run the focused fee-boundary test after adding that test case. Restore the submitted setting if demonstrating on the packaged copy.

**Video link:** [placeholder - no video supplied]

