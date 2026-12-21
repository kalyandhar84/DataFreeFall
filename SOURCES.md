# Connector catalog

Use the JSON object as the REST body or as the MCP query tool's params field. Inputs use exact keys and string values. A blank object is required for freight. Example values are illustrative. Source links identify API routes and can require additional parameters.

## Public datasets

| Source | Coverage | Example | Configuration |
|---|---|---|---|
| [worldbank](https://api.worldbank.org/v2/country) | Manufacturing value added, constant USD, ISO3 | `{"country": "USA", "year": "2022"}` | None |
| [comtrade](https://comtradeapi.un.org/public/v1/preview/C/A/HS) | Annual global imports by reporter (M49) and HS, preview | `{"reporter": "842", "year": "2023", "hs": "842710"}` | None |
| [eurostat](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_inpr_a) | Annual industrial production index, manufacturing | `{"geo": "DE", "year": "2023"}` | None |
| [bls](https://api.bls.gov/publicAPI/v1/timeseries/data) | US labor series, recent history | `{"series": "CES3000000001"}` | None |
| [unido](https://stat.unido.org/portal/dataset) | Competitive Industrial Performance index, ISO3 | `{"country": "USA", "year": "2022"}` | None |
| [bts](https://data.bts.gov/resource/keg4-3bc2.json) | Inbound truck crossings by US port and month | `{"port": "2402"}` | None |
| [trade](https://comtradeapi.un.org/public/v1/preview/C/A/HS) | Bilateral equipment trade, value and reported quantities, X export or M import | `{"reporter": "842", "partner": "124", "hs": "842710", "year": "2023", "flow": "X"}` | None |
| [naics](https://www.census.gov/naics/2022NAICS/2022_NAICS_Descriptions.xlsx) | US 2022 NAICS industry definition | `{"naics": "333924"}` | None |
| [metals](https://pubs.usgs.gov/periodicals/mcs2026) | USGS 2026 annual prices or steel mill PPI, 2021-25 | `{"material": "lithium"}` | None |
| [patent](https://patents.google.com/patent) | Google Patents publication lookup | `{"publication": "US12675115B2"}` | None |
| [openalex](https://api.openalex.org/works) | Research works | `{"term": "warehouse automation"}` | None |
| [crossref](https://api.crossref.org/works) | Research title search | `{"term": "forklift safety"}` | None |
| [datacite](https://api.datacite.org/dois) | Research datasets | `{"term": "robotics"}` | None |
| [freight](https://data.bts.gov/resource/crem-w557.json) | BTS monthly US freight transportation services index | `{}` | None |
| [awards](https://api.usaspending.gov/api/v2/search/spending_by_award/) | US federal procurement contracts | `{"term": "forklift"}` | None |
| [shipments](https://www.census.gov/manufacturing/m3/prel/table1p.xlsx) | Census M3 shipments (seasonally adjusted USD millions) | `{"industry": "All manufacturing"}` | None |
| [orders](https://www.census.gov/manufacturing/m3/prel/table2p.xlsx) | Census M3 orders (seasonally adjusted USD millions) | `{"industry": "All manufacturing"}` | None |
| [inventories](https://www.census.gov/manufacturing/m3/prel/table4p.xlsx) | Census M3 inventories (seasonally adjusted USD millions) | `{"industry": "All manufacturing"}` | None |
| [logistics](https://api.worldbank.org/v2/country) | Logistics performance score, latest nonempty annual observations | `{"country": "USA"}` | None |
| [ports](https://api.worldbank.org/v2/country) | Container port traffic (TEU), latest nonempty annual observations | `{"country": "USA"}` | None |
| [rail](https://api.worldbank.org/v2/country) | Rail freight (million ton-km), latest nonempty annual observations | `{"country": "USA"}` | None |
| [hightech](https://api.worldbank.org/v2/country) | High technology exports (current USD), latest nonempty annual observations | `{"country": "USA"}` | None |
| [employment](https://api.worldbank.org/v2/country) | Industry share of employment (%), latest nonempty annual observations | `{"country": "USA"}` | None |
| [turnover](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_intv_m) | Manufacturing turnover (2021=100, unadjusted) | `{"geo": "DE", "month": "2024-01"}` | None |
| [production](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_inpr_m) | Manufacturing production (2021=100, unadjusted) | `{"geo": "DE", "month": "2024-01"}` | None |

## Optional integrations

| Source | Coverage | Example | Configuration |
|---|---|---|---|
| [fred](https://api.stlouisfed.org/fred/series/observations) | US economic series, latest observations | `{"series": "IPMAN"}` | FRED_API_KEY |
| [census](https://api.census.gov/data/timeseries/intltrade/imports/hs) | US monthly general imports, HS, USD | `{"month": "2024-01", "hs": "842710"}` | CENSUS_API_KEY |
| [eia](https://api.eia.gov/v2/electricity/retail-sales/data/) | US monthly industrial electricity price by state, cents/kWh | `{"state": "IN"}` | EIA_API_KEY |
| [sec](https://data.sec.gov/submissions) | EDGAR recent filing history by company CIK | `{"cik": "0000037996"}` | SEC_USER_AGENT |
| [financials](https://data.sec.gov/api/xbrl/companyconcept) | SEC company US GAAP facts in USD | `{"cik": "0000037996", "concept": "Assets"}` | SEC_USER_AGENT |
| [osha](https://www.osha.gov/severe-injury-reports) | Federal severe injury CSV, narrative keyword filter | `{"term": "forklift"}` | OSHA_CSV |

## Interpretation

- **Trade** uses UN Comtrade reporter and partner codes. Set flow to X for exports or M for imports. Read primaryValue alongside qty, qtyUnitAbbr, netWgt and estimation flags. Quantities can be absent. Imports and exports can use different valuation bases. HS 842710 and US NAICS 333924 overlap but describe products and establishments respectively. They are not a one-to-one mapping.
- **Census M3** filters industry labels by a case-insensitive substring and returns up to three monthly values per matched row. A trailing p indicates preliminary and r revised. Repeated labels can occur. Inventories are stocks. Orders and shipments are flows. Verify periods before comparing.
- **Metals** parses the 2026 USGS summaries for 2021–25. Steel is a PPI, copper a US cathode price and lithium a battery-grade carbonate price. The latest year is estimated. This is not a spot price feed.
- **World Bank** annual series use ISO3 codes. The latest observation can vary by country. Industry employment includes sectors outside manufacturing. Eurostat uses two-letter geography codes and monthly YYYY-MM or annual YYYY periods.
- **Patents** accepts a publication identifier including kind code. It returns a title and link, not a keyword search. Research and procurement matches require relevance checks.
- **SEC** requires SEC_USER_AGENT with organization and monitored contact email. Financials accepts Assets, Liabilities, NetIncomeLoss or Revenues. USD facts can include repeated filings and different reporting periods. Do not sum them without reviewing contexts.
- **OSHA** requires a locally extracted [official severe injury CSV](https://www.osha.gov/severe-injury-reports). Set OSHA_CSV to its path on the server. The case-insensitive filter checks Final Narrative and returns matching records in file order. This excludes fatalities and is limited to federal jurisdiction. Review narratives for sensitive information before sharing.
- **Provider setup** [FRED](https://fred.stlouisfed.org/docs/api/api_key.html), [Census](https://api.census.gov/data/key_signup.html), [EIA](https://www.eia.gov/opendata/) and [SEC](https://www.sec.gov/developer) have separate access requirements. Set credentials in the server environment and restart the server. Never pass secrets through a query.
