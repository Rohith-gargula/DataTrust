# Data dictionary

## Reference datasets

| Dataset / field | Type | Definition |
|---|---|---|
| ecb_fx.currency | string | USD, GBP or JPY; quote currency units per EUR |
| ecb_fx.date | ISO date | ECB reference rate date |
| ecb_fx.rate | number | Reference exchange rate, strictly positive |
| weather_daily.city | string | Berlin, London or Tokyo |
| weather_daily.date | ISO date | UTC calendar date |
| weather_daily.temp_max_c | number | Daily maximum air temperature, °C |
| weather_daily.temp_min_c | number | Daily minimum air temperature, °C |
| weather_daily.precip_mm | number | Daily accumulated precipitation, millimetres |

## Audit/BI exports (latest batch)

| File | Grain | Meaning |
|---|---|---|
| runs.csv | batch + run | Dataset/scenario status, observed input count, elapsed time, input/reference hashes, simulation indicator and published count |
| checks.csv | batch + run + rule | PASS/FAIL/SKIP, severity, violation count, detail, sample evidence, recommended remediation |
| incidents.csv | batch + run + failed/skipped rule | Triage-ready rule evidence joined with scenario/gate metadata |
| faults.csv | batch + injected scenario | Expected failing rule, whether detected, gate disposition, published count |
| sources.csv | source response | Original query, retrieval UTC, raw hash, bytes, provider, source row count |
| build_summary.json | batch | Aggregate release metrics and contract/reference identity |
| replay_snapshot.json | batch | Complete embedded dashboard data |

`is_simulated=1` identifies an intentionally modified dataset, not an actual provider failure. `expected_detected=1` means the target rule failed as intended; it is not measured production predictive accuracy. `violations` refers to rule-specific units such as rows, keys or entities; do not sum it as unique corrupted records. `elapsed_ms` is local rule-evaluation runtime, not end-to-end source latency.

The local SQLite database is generated at `data/datatrust.sqlite`; see [schema.sql](../sql/schema.sql) for physical fields, keys and constraints.
