# DataFreeFall v0.3.0

- 60 catalog queries across shared MCP, REST and Python interfaces. All 31 v0.2.0 names remain available.
- Added monthly bilateral trade, tariffs, economic series, corporate filings and announcement discovery, bounded PDF reading, procurement, patents, safety, research and news.
- Added query freshness, provider flags, configuration presence and cache-aware retrieval metadata.
- Public smoke run passed 49 checks, including an empty active-alert response and the news fallback. Eleven configured integrations had offline tests only. See SOURCES.md for access requirements and limitations.
- No credentials, private deployment files or provider datasets are included.

# DataFreeFall v0.2.0

This release adds bilateral equipment trade, three Census M3 tables, NAICS lookup, USGS materials, industrial production and turnover, freight and port indicators, employment, high-tech exports, procurement, patent lookup and research discovery. It also adds SEC financial facts and local OSHA CSV support.

- 25 public dataset queries returned records in the release smoke run. They share providers and quotas. The suite checks availability, not the accuracy of every value.
- Six optional integrations were tested with synthetic inputs only. FRED, Census trade, EIA and both SEC queries require configuration. OSHA needs a local file.
- MCP supports stdio and local Streamable HTTP with read-only annotations. REST and Python remain compatible with the v0.1 examples. Upgrade with `python -m pip install --upgrade .` and restart existing processes.
- [Connector examples](SOURCES.md) and [ChatGPT setup](CHATGPT.md) describe coverage and access.

## v0.1.0

Initial release with ten connectors, REST, Python, stdio MCP and HS code reference.
