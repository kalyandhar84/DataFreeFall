# DataFreeFall v0.2.0

This release adds bilateral equipment trade, three Census M3 tables, NAICS lookup, USGS materials, industrial production and turnover, freight and port indicators, employment, high-tech exports, procurement, patent lookup and research discovery. It also adds SEC financial facts and local OSHA CSV support.

- 25 public dataset queries returned records in the release smoke run. They share providers and quotas. The suite checks availability, not the accuracy of every value.
- Six optional integrations were tested with synthetic inputs only. FRED, Census trade, EIA and both SEC queries require configuration. OSHA needs a local file.
- MCP supports stdio and local Streamable HTTP with read-only annotations. REST and Python remain compatible with the v0.1 examples. Upgrade with `python -m pip install --upgrade .` and restart existing processes.
- [Connector examples](SOURCES.md) and [ChatGPT setup](CHATGPT.md) describe coverage and access.

## v0.1.0

Initial release with ten connectors, REST, Python, stdio MCP and HS code reference.
