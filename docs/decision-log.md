# Decision log

## D-01: Change exactly four days before departure

- **Status:** PENDING confirmation from the assignment owner.
- **Question:** Does exactly four days use Rs 3,000 or Rs 3,500 per adult?
- **Runtime placeholder:** The code currently assigns the exact boundary to the within-four-days tier (Rs 3,500 adult / Rs 1,750 child) using `PENDING_EXACTLY_FOUR_DAYS_IS_WITHIN_WINDOW` in `lifecycle.py`.
- **Why:** The brief explicitly says the boundary is not confirmed. Keeping one named function and setting makes the assumption visible and easy to change without blocking other flows.

## D-02: Invalid add-on request handling

- **Decision:** Refuse the invalid add-on only, retain the valid passenger booking, write a short explanation in the command event's `reason`, and reserve no inventory or fee for the refused add-on. Party-rule failures such as too many infants still reject the whole PNR.
- **Reason:** The supplied traps continue with later `CHANGE` commands for PNR018/PNR021 and call out the infant's Rs 1,500 fare. Treating XL/baggage as add-ons preserves those scenarios while honoring the refusal rules.

## D-03: Baggage blocks

- **Decision:** Charge each started 5 kg block at Rs 1,500, while consuming the exact requested kg from inventory.
- **Reason:** The source says “per 5 kg” but supplies examples only at multiples of five. Rounded-up blocks make partial requests chargeable and the rule is isolated in `pricing.baggage_charge()`.

## D-04: Seat inventory on change

- **Decision:** Seat selection is carried on change because the input schema has no seat-map or seat-count inventory. Flight-level baggage inventory is enforced explicitly.

## D-05: Output interpretation

- **Decision:** Fare rows snapshot the current itinerary fare breakdown and current status when `PRINT_PNR` is processed. Rejected PNRs have event rows and no passenger fare rows. The event log excludes PRINT commands because the schema requires a timestamp but print commands contain none.

## D-06: Airport baggage quantity

- **Status:** Input-schema limitation.
- **Decision:** The supplied passenger token has only `PREPAID_BAG_KG`; it has no airport-baggage quantity or purchase command. Values above the 30 kg prepaid maximum are refused as the sample trap specifies. Rs 550/kg airport baggage cannot be charged from the supplied input and is not inferred from prepaid weight.
- **Follow-up:** Add an airport-baggage field or command if the assignment owner wants that fee exercised. Keep the supplied sample grammar unchanged.

