# Interview preparation

## 30-second summary

DataTrust demonstrates how to prevent unreliable data from reaching a reporting layer. It processes real ECB exchange rates and historical weather data, evaluates declarative contracts, stores incident evidence in a SQL audit warehouse and provides an interactive triage dashboard. I can replay ten isolated fault scenarios, explain why the rules detect each and verify that none of the simulated records reach published observations.

## Questions to practice

**Why not just clean the data silently?** A silent repair can conceal an upstream defect and change the meaning of a business metric. Rule outcomes and evidence make the decision traceable.

**How did you handle missing dates?** The expected key set uses each provider's calendar and configured entity domain; ECB business days differ from daily weather.

**Why use a warning for drift?** A distribution shift might reflect a genuine market or weather change. It should be investigated rather than automatically “corrected.”

**How do you prevent a bad run from reaching BI?** The application gate requires a real PASS run, and the relational publication trigger enforces this policy at insert time. Tests attempt invalid publication.

**What does 10/10 mean?** Every targeted rule fired for its selected controlled flaw. It does not imply perfect production accuracy.

**What would you implement next?** A rolling reference baseline, persistent acquisition failure logs, scheduling, alert routing, calibrated thresholds and a production warehouse.

## CV-ready evidence

After running the project and understanding its implementation, adapt descriptions such as:

- Developed a reproducible Python ETL and SQL data-quality monitoring case study using 924 real historical FX and weather observations from four API responses.
- Evaluated 137 contract checks across 12 replay runs; detected ten targeted injected faults and prevented all simulated observations from entering the published dataset.
- Built an interactive incident-triage dashboard and audit warehouse with data lineage, SQL analytical views, and 24 automated Python tests.

Keep portfolio authorship and tool assistance accurate in interviews. Do not describe the simulations as real corporate incidents or claim a deployed production service.
