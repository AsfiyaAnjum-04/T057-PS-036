# Week 3 – Full rules and test map

The tests under `tests/` use small in-memory flights to isolate decisions and a temporary directory to verify output files. The supplied command stream is also run as an integration smoke check.

| Rule / scenario | Test coverage |
|---|---|
| BR-01 nested inventory, authorization, flight capacity | `test_nested_availability_and_authorization`; `test_capacity_blocks_overbooking` |
| BR-02 whole-party fare ladder | `test_whole_party_moves_to_next_bucket_that_fits` |
| BR-03 age, infant fee/seat, infant limits | `test_age_boundaries_and_flat_infant`; `test_one_infant_per_adult` |
| BR-04 fees, tax base, rounding | `test_decimal_fare_components_and_rounding` |
| BR-05 baggage limits, pricing, inventory | `test_baggage_limit_and_inventory`; `test_baggage_fee_uses_five_kg_blocks` |
| BR-06 seats and meal storage | `test_seat_restrictions_and_meal_is_not_priced` |
| BR-07 hold notice, ticket, expiry | `test_hold_boundaries_ticket_and_expiry` |
| BR-08 changes and fare difference | `test_change_zero_difference_and_change_fee`; `test_change_never_refunds_lower_fare` |
| BR-09 cancel windows and no-show | `test_cancel_exact_72_hours_and_inside_two_hours`; `test_no_show_udf_only_and_claim_window` |
| BR-10 add-on refunds | `test_addons_refund_only_beyond_72_hours`; `test_change_forfeits_unavailable_baggage` |
| BR-11 closed bucket release | `test_cancel_closed_bucket_reallocates_upward` |
| BR-12 group rules and discount | `test_group_requires_m_or_y_and_discount_includes_child`; `test_group_cannot_be_held` |
| CSV schemas, command order, sample edge cases | `test_reports_have_exact_headers_and_rows`; `test_sample_command_stream_smoke` |

Rejections are asserted to preserve inventory. Events use only `OK` or `REJECTED`; passenger status uses the allowed state values from the sample README.

