# Measurement Pairing Assurance (DEF-05)

## Original defect
Timeline extraction could associate a measurement with a timestamp based on text proximity (within 180 characters), allowing:
- one value to be copied to unrelated timestamps, and
- a value from a neighbouring row to be borrowed by an event lacking its own measurement.

## Root cause
`extract_timestamp_measurement_pairs` in `src/pharmaguard/agents/common.py` paired by character distance across the flattened text, not by structural row identity.

## Fix
Pairing is now **same physical line (row) only**, left-to-right:
- a timestamp never borrows a measurement from another line;
- a measurement is never reused;
- a timestamp without a same-row measurement is returned as `(epoch, None)` (explicitly ambiguous, no fabricated event);
- a measurement without a same-row timestamp is preserved as `(None, measurement)` so no source value disappears.

Downstream, the timeline stores `event_time=None` rather than inventing a time, and the sufficiency gate treats such events as carrying no measured value.

## Adversarial suite
`tests/regression/test_measurement_pairing.py`: 25 hand-labelled fixtures (normal row, two sensors, identical timestamps, missing time/value/unit, newline-separated values, wrapped rows, multi-page tables, repeated timestamps, unordered rows, multiple decimals, decimal comma, negative values, ambiguous dates, timezone suffix, duplicates, split chunks, reversed column order, similar text, sensor mismatch, invalid unit, ambiguous continuation, missing row metadata).

Measured on the suite:
- True pairings: all labelled pairs.
- **False pairings: 0** (hard requirement).
- Missed pairings: 0.
- Precision: 1.0.
- Recall: 1.0.
- Ambiguous/unresolved pairs: > 0 (abstention is exercised, not avoided).
- Abstention rate: reported by the metric test.

## Regression
- Original defect test: `test_original_defect_regression` - only one measurement for three timestamps.
- Timeline, agent, and E2E tests re-run after the fix.

## Remaining limits
- Rows that exist only in flattened text without line structure cannot be paired; the system abstains.
- Decimal-comma values are not parsed (they are preserved as unpaired text, not guessed).
- Multi-line "Time: ... / Value: ..." blocks abstain unless a structural record identifier is added in the future.
