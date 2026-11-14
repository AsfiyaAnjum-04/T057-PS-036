# Viva guide

## Nested inventory

Each bucket starts with its own authorized seats less seats already sold at opening. New sales and holds also consume availability in all cheaper buckets. The flight capacity is a second ceiling. A whole booking uses one bucket, so a three-seat request skips any class with fewer than three seats.

## Fare construction

The fare module uses `Decimal`, rounds percentage-derived amounts to two places with `ROUND_HALF_UP`, applies child reduction and group discount to base, then calculates fuel and GST. Airport fee, UDF, seat, and prepaid baggage are separate components. Infants have one flat Rs 1,500 charge.

## Design decisions

The four-day change fee boundary is explicitly pending and isolated behind one function and constant. The source data gives no seat-map capacity, so requested seat types carry on change. Baggage is the only finite add-on inventory in the input.

## Suggested live change

Ask whether the exact four-day boundary should be near or far tier. Change `PENDING_EXACTLY_FOUR_DAYS_IS_WITHIN_WINDOW` and use a focused boundary test to demonstrate the effect. For a separate rule change, change the baggage block price in `pricing.baggage_charge()` and update its test.

