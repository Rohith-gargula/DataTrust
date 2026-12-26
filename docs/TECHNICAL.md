# Technical design

## Purpose and execution model

This is a local, reproducible batch quality-monitoring demonstration, not a deployed enterprise service. The default pipeline reads a fixed historical snapshot, validates normalized reference integrity, runs two real baseline checks and ten isolated controlled fault scenarios, and persists the outcomes in a SQLite warehouse. Each execution has a batch UUID; the audit database retains separate executions while the CSV/JSON/HTML exports represent the latest completed batch.

1. Extract: ECB Data API CSV and Open-Meteo historical weather JSON. The downloader records the raw response hash, URL, UTC retrieval time, byte count and source row count.
2. Normalize: retain currency/date/rate or city/date/max/min/precipitation, with explicit numeric and date types. The reference manifest separately records SHA-256 hashes of the normalized records. Raw cache is local and excluded from version control.
3. Validate: compare each dataset with its contract in `config/contracts.json` and compare normalized record hashes against the manifest. Each simulation copies the baseline before injecting a single controlled fault.
4. Persist: store run metadata, rule results, evidence, and accepted observations transactionally. A foreign key and publication trigger protect the published table.
5. Present: analytical SQL views supply the latest replay CSV and JSON exports; the dashboard embeds that exact payload and requires no API calls from the browser.

## Data contract and rules

All required fields are defined in the JSON configuration. Grain is currency/date or city/date.

| Rule | Severity | Meaning |
|---|---|---|
| Schema shape | ERROR | Required field set must match the declared contract |
| Required values | ERROR | Required values cannot be missing/null |
| Field types | ERROR | Declared strings, numeric values and ISO dates must validate |
| Entity domain | ERROR | Entity belongs to the configured currency/city set |
| Unique key | ERROR | Entity/date key is unique |
| Calendar coverage | ERROR | Expected entity/date pairs are present |
| Calendar membership | ERROR | No unexpected dates or entities |
| Row volume | WARN | Absolute count deviation must be at most 5% of expected |
| Period freshness | ERROR | Latest historical date per entity is within its configured tolerance of the final expected calendar date |
| Numeric bounds | ERROR | FX rate > 0; weather ranges specified in contract |
| Cross field (weather only) | ERROR | Minimum temperature <= maximum temperature |
| Median shift | WARN | Matched entity medians compared to reference; ECB relative difference >10%, weather maximum-temperature absolute difference >5°C; minimum 20 samples |

The ECB working-day calendar excludes weekends and applicable TARGET closure dates within the specified six-month window (Jan 1, Mar 29, Apr 1, May 1). Weather is daily in UTC. The expected calendar is deliberately bounded to the configured dates; changing the window requires updating closures as appropriate. Period freshness checks against the historical window end, not today's clock.

Rules record PASS, FAIL or SKIP, with severity, violation counts, evidence examples and a remediation suggestion. A skipped evaluation fails closed: an error-level skip blocks publication, while a warning-level skip triggers review. Bounds/drift thresholds are illustrative analytical policy choices, not statistically calibrated model thresholds or provider guarantees.

## Publication gate

- PASS: all rules pass; only real (non-simulated) observations may be published.
- REVIEW: warnings or incomplete rule assessment; observations held for investigation.
- BLOCKED: one or more error-level failures or skips; observations withheld.

The SQL trigger rejects any attempt to insert published observations for simulated or non-PASS runs. The application also checks the observed publication count against the warehouse count. Baselines and simulations remain separately labelled throughout SQL and dashboard exports; a warning scenario can never enter published data.

## SQL design

- `audit_batch`: one execution and contract/reference identity.
- `audit_run`: one dataset/scenario evaluation per batch.
- `check_result`: individual rule outcomes with evidence.
- `published_observation`: accepted observations at batch/run/entity/date grain.
- Views: run summary, incident triage, targeted fault detection, batch health.

`sql/analyst_queries.sql` demonstrates incident prioritisation, failure-frequency aggregation, latest batch selection, historical batch comparison using LAG, and a publication-leakage check. All queries are executed in the test suite. Replaying a batch generates another audit history entry, not an overwrite; observations are versioned by batch rather than deduplicated across different batch IDs.

## Execution

```powershell
python -m datatrust.pipeline
python -m unittest discover -s tests -v
python -m datatrust.pipeline --fetch
```

The Python tests validate calendar counts, source hashes, expected faults, the publication trigger, audit append behavior, analytical SQL and embedded dashboard/data consistency. GitHub Actions is configured for reproducible offline checks. The browser smoke script is optional:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
```

Set `CHROMIUM_PATH` if an alternate Chromium executable is needed. The browser smoke checks the released full replay; rerun the default pipeline after baseline-only mode.

## Limitations and production path

- This is a fixed historical case study. The ten simulated scenarios test targeted rule sensitivity; they do not estimate operational precision, recall, anomaly prevalence, real downtime, or SLA compliance.
- Drift compares to the included reference rather than a rolling independent baseline. Thresholds should be calibrated on several periods and monitored over time.
- The normalization layer can fail before the audit warehouse is created if an upstream API is unavailable or changes incompatibly. Source-adapter failures are not yet logged as warehouse incidents.
- SQLite is appropriate for the single-user local demonstration. Concurrent production ingestion, scheduling, alert delivery, service-level objectives, RBAC and warehouse migrations are future extensions.
- The dashboard represents the last completed replay only; underlying data, code and outcomes are inspectable. No live monitoring, hosted backend or production integration is claimed.
- API terms and attribution apply to source retrieval and reuse; a refreshed API response can differ from the captured reference. See the [data license](../DATA_LICENSE.md).
