# DataTrust | Data Reliability Observatory

![DataTrust project cover](https://raw.githubusercontent.com/Rohith-gargula/Rohith-gargula/main/gallery/DataTrust-cover.svg)

A reproducible data-quality and ETL monitoring portfolio project that answers a practical business question: **can downstream analysts trust the data before publishing it?**

DataTrust extracts real historical FX and weather data, applies versioned data contracts, records validation evidence in a SQL audit warehouse, and separates trusted observations from deliberately corrupted test inputs. A browser dashboard lets analysts investigate failures and decide what to quarantine, correct or review.

## Results at a glance

| Verified result | Value |
|---|---:|
| Real historical observations | 924 |
| Source responses captured | 4 |
| Valid reference datasets | 2 / 2 |
| Targeted controlled faults detected | 10 / 10 |
| Quality rule executions | 137 |
| Simulated runs blocked / held for review | 9 / 1 |
| Real observations published | 924 |
| Simulated observations published | 0 |

**Interpretation:** these are measured results for the included historical snapshot and ten intentionally injected scenarios, not a claim about production incident detection or live service availability.

## Interactive dashboard

[Launch Live Dashboard](https://rohith-gargula.github.io/DataTrust/)

[Open the dashboard source](dashboard.html) or open `dashboard.html` in your browser after cloning. The standalone dashboard needs no server or external JavaScript libraries.

<details>
<summary>View DataTrust incident triage dashboard</summary>

![DataTrust incident triage dashboard](docs/dashboard-preview.png)

</details>

## Business use case

A reporting system can contain duplicate keys, missing dates, incompatible schemas, implausible values or silently changed distributions. Instead of allowing unchecked data into a BI layer, DataTrust provides an explicit publication gate, rule-level evidence, source lineage and recommended remediation.

## Skills demonstrated

| Capability | Implementation |
|---|---|
| Python and REST API extraction | ECB CSV and Open-Meteo JSON ingestion; normalized records and SHA-256 lineage |
| ETL and data quality | Configuration-driven contracts, calendar-aware validation, drift checks and fault injection |
| SQL and data modelling | SQLite relational audit mart, constraints, publication trigger, analytical views, CTEs and window functions |
| Business intelligence | Interactive filtering, incident investigation, quality KPIs and CSV export |
| Software quality | 24 automated Python tests, actual-browser smoke test, reproducible offline replay and CI workflow |

## Data and scope

- **ECB reference exchange rates:** USD, GBP and JPY against EUR; 378 observations across the TARGET working-day calendar.
- **Open-Meteo historical weather:** Berlin, London and Tokyo; 546 daily observations of minimum/maximum temperature and precipitation; UTC.
- Historical window: **1 January – 30 June 2024**. Source URLs, retrieval timestamps and hashes are included in [the reference manifest](data/reference/manifest.json).

See [data attribution and terms](DATA_LICENSE.md). The reference data is real historical data, while the fault scenarios are explicitly simulated.

## Architecture

```mermaid
flowchart LR
  A[Official data APIs] --> B[Python extraction and normalization]
  B --> C[Verified reference snapshot]
  C --> D[Versioned data contracts]
  C --> E[Controlled fault injection]
  E --> D
  D --> F[SQLite audit warehouse]
  D --> G{Publication gate}
  G -->|Real and PASS| H[Published observations]
  G -->|Blocked or review| I[Quarantine evidence]
  F --> J[SQL views and CSV exports]
  J --> K[Incident dashboard]
```

## Run locally

Requires Python 3.10+; core pipeline uses Python's standard library. Run from the repository root in PowerShell or a terminal:

```powershell
python -m datatrust.pipeline
python -m unittest discover -s tests -v
```

This replays the bundled verified historical snapshot without Internet access, writes a local SQLite database, exports the evidence and regenerates the dashboard. Open `dashboard.html` in your browser.

Optional reacquisition from the data providers:

```powershell
python -m datatrust.pipeline --fetch
```

Use `--refresh` to replace cached raw responses with new API responses. Source revisions can change results; the included reference is the reproducible release snapshot. Use `--baseline-only` for reference validation without simulated faults, then rerun the default command for the full demonstration.

## Explore the project

- [Technical design and limitations](docs/TECHNICAL.md)
- [Measured findings and fault evidence](docs/FINDINGS.md)
- [Data dictionary](docs/DATA_DICTIONARY.md)
- [SQL analyst queries](sql/analyst_queries.sql)
- [Interview preparation](docs/INTERVIEW.md)
- [Data contracts](config/contracts.json)
- [Reproducible tests](tests/test_datatrust.py)

The GitHub Actions workflow runs the offline replay and Python tests after push. GitHub Pages can serve the generated `docs/index.html` from the default branch's `/docs` directory.

## License

Original project code and documentation are provided under the [MIT License](LICENSE), to the extent the project author holds the relevant rights. Third-party source data is excluded and remains subject to [its respective terms](DATA_LICENSE.md).
