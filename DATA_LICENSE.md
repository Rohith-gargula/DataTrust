# Data attribution and reuse

The MIT software license covers original project code and documentation only, to the extent the author holds relevant rights. Third-party source data and related source extracts are not relicensed under MIT.

## European Central Bank

Source: ECB Data Portal, EXR daily reference exchange rates, USD/GBP/JPY against EUR, January–June 2024. The ECB's publicly released statistics may be reused with source acknowledgement under its applicable data-use terms. Data has been normalized for analysis. This project is independent and is not endorsed by the ECB.

- Data portal: https://data.ecb.europa.eu/
- Data API documentation: https://data.ecb.europa.eu/help/api/overview
- ECB copyright and legal notice: https://www.ecb.europa.eu/services/disclaimer/html/index.en.html

## Open-Meteo

Source: Open-Meteo Historical Weather API, using Copernicus weather reanalysis data; Berlin, London, Tokyo, January–June 2024. Open-Meteo data is supplied under Creative Commons Attribution 4.0 (CC BY 4.0); appropriate source attribution is required. The included reference records are normalized from the source responses; controlled weather fault scenarios are modified copies for testing. The free/open-access API is intended for non-commercial use under its API terms; consult the provider's terms for commercial integrations.

- Historical weather API: https://open-meteo.com/en/docs/historical-weather-api
- Terms: https://open-meteo.com/en/terms
- CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
- Copernicus Climate Data Store: https://cds.climate.copernicus.eu/

Exact API URLs, retrieval times, raw response hashes and normalized reference hashes appear in `data/reference/manifest.json`. The shipped reference is limited to the captured historical sample. Raw downloaded responses are cached locally and not included in the repository archive.
