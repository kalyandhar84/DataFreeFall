# DataFreeFall

[![Tests](https://github.com/kalyandhar84/DataFreeFall/actions/workflows/test.yml/badge.svg)](https://github.com/kalyandhar84/DataFreeFall/actions/workflows/test.yml)

Query manufacturing, material handling and freight data from Python, REST or an MCP client. Version **0.3.0** offers **49 public queries** and **11 setup-dependent queries**. These are dataset-level connectors across multiple providers. Several reuse a provider's API. No LLM subscription or database is required.

**[Architecture and data flow](docs/ARCHITECTURE.md)** | [Connect to ChatGPT](CHATGPT.md) | [All connector examples](SOURCES.md) | [Release notes](CHANGELOG.md) | [Roadmap](ROADMAP.md)

## Configure sources

Copy [sourceconfig.env.example](sourceconfig.env.example) to `sourceconfig.env` in the server working directory. In PowerShell, run this once.

```powershell
if (!(Test-Path sourceconfig.env)) { Copy-Item sourceconfig.env.example sourceconfig.env }
```

Edit the local file, then restart the server or Python process. With no file, all built-in queries are available by default. For MCP clients that start elsewhere, set `DFF_CONFIG` to the absolute file path in the server launch environment. A missing explicit file or unknown connector name stops startup. Environment variables override file values, including empty strings.

```dotenv
# Only list and allow these sources
DFF_ENABLED=orders,shipments,trade_monthly,fred_unrate
DFF_DISABLED=shipments
DFF_FRED_SERIES=UNRATE
```

This example exposes orders, monthly trade and a new FRED unemployment series. Query `fred_unrate` with `{}`. Use `DFF_ENABLED=*` to include every connector, or leave it empty to enable none. Disabled IDs always take priority. Remove a custom series from both the series list and any explicit selection lists to delete it. PDF reading requires both report_page and an enabled supporting report index.

Use [SOURCES.md](SOURCES.md#registration-and-local-settings) for provider keys. Keep credentials in the ignored local file or service settings. Never commit secrets to the example. In Docker use a read-only file mount and set DFF_CONFIG to the container path. On Azure use App Service settings. Check `list_sources` after restart. Filters apply to MCP, Python and REST queries. They are not user access controls.

New FRED CSV series use fixed provider URLs. A different provider needs a [Python adapter and tests](CONTRIBUTING.md). Add its connector ID and any required setting to the example.

## Freshness and coverage

Check `list_sources` for the expected cadence and whether a required setting is present.
`configured` does not check a credential's validity. Each query reports the version,
actual endpoint, retrieval time and a `freshness` object for the returned sample.
A historical query can correctly be flagged old. Unknown dates stay unknown.
See [the source guide](SOURCES.md#freshness) for thresholds, limitations and registration links.

```python
from datafreefall import query
r = query("trade_monthly", {"reporter":"842","partner":"156","flow":"M",
                            "month":"2025-01","hs":"842710"})
print(r["freshness"], r["records"])
print(query("capacity", {}, 12)["records"])
```

## Questions to try

| Question | Sources |
|---|---|
| How do US orders compare with shipments and inventories? | orders, shipments, inventories |
| What was the value and quantity of electric lifting trucks exported to Canada? | trade with flow X, reporter 842, partner 124, HS 842710 |
| What does NAICS 333924 cover? | naics |
| How have material costs changed? | metals with steel, copper or lithium |
| Who received federal forklift contracts? | awards |
| Which papers and datasets discuss warehouse automation? | crossref, openalex, datacite |

## Try a forklift trade query

Use Python 3.11–3.13 in a virtual environment. From a terminal with Git installed, run

```sh
git clone https://github.com/kalyandhar84/DataFreeFall.git
cd DataFreeFall
python -m venv .venv
# PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux users should run source .venv/bin/activate instead
python -m pip install .
python -m datafreefall rest
```

Open [interactive API docs](http://127.0.0.1:8000/docs). In another terminal run this Python example. It uses only the standard library.

```python
import json
from urllib.request import urlopen

base = "http://127.0.0.1:8000/v1"
sources = json.load(urlopen(base + "/sources"))
body = json.dumps(sources["comtrade"]["example"]).encode()
from urllib.request import Request
request = Request(base + "/query/comtrade", data=body,
                  headers={"Content-Type": "application/json"})
print(json.load(urlopen(request)))
```

This asks for US imports from the world in 2023 under HS 842710. The heading includes electric self-propelled lifting works trucks beyond forklifts. Trade value is not equipment sales or unit volume. Check quantity units, estimation flags and classification revisions before comparing years.

## Python

```python
from datafreefall import list_sources, equipment_codes, query

print(equipment_codes())
print(query("comtrade", {"reporter": "842", "year": "2023", "hs": "842710"}))
for name, spec in list_sources().items():
    print(name, spec["example"], spec["requires"])
```

## MCP over stdio

Install the package as above. Point your MCP client to the **absolute path** of that environment's Python executable. Run `python -c "import sys; print(sys.executable)"` to find it. Use forward slashes in Windows JSON paths.

```json
{
  "mcpServers": {
    "datafreefall": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-m", "datafreefall", "mcp"]
    }
  }
}
```

Try asking your agent to call `list_sources`, find electric trucks in `equipment_codes`, then call `query` with the Comtrade example and explain the units. MCP inputs use the shape `{"source":"unido","params":{"country":"USA","year":"2022"},"limit":1}`. Set provider environment variables in the server process. Keep secrets out of prompts and source control.

## Connector reference

See the [complete catalog](SOURCES.md) for every endpoint, exact parameters and environment variable. All input values are strings. Use the documented examples as starting points. Run `python smoke.py` to check all 49 public examples. The check contacts third parties and uses their rate limits. Failures may be temporary.

## REST contract

- `GET /health` reports process version and connector count. It does not probe providers.
- `GET /v1/sources` returns the catalog and required parameter examples.
- `GET /v1/equipment` lists selected HS codes.
- `POST /v1/query/{source}?limit=10` takes the example object directly as JSON. Limit is 1–100. Unknown parameters and missing configuration return 400, malformed types 422 and provider failures 502.
- `GET /openapi.json` provides the machine-readable schema.

Results include source, base endpoint, parameters, description, UTC retrieval time, cache flag and records. Field names and units vary by provider. The first page may be incomplete. Empty records and nulls must not be interpreted as zero. The process keeps up to 128 queries in memory for five minutes. Quotas still apply.

## Docker

```sh
docker build -t datafreefall:0.3.0 .
docker run --rm -p 127.0.0.1:8000:8000 datafreefall:0.3.0
```

Use locally. REST has no authentication. Add access controls, TLS and quota enforcement before sharing. Treat provider text as untrusted data. Avoid HTTP debug logs because providers may use keys in URLs.

## Development and licensing

Run `python -m unittest -v` after installing. The suite uses simulated upstreams and launches an MCP subprocess. See [Contributing](CONTRIBUTING.md).

[Apache 2.0](LICENSE) covers the code. Provider terms govern data access, retention, commercial use and redistribution. Review them before use, especially the [UN Comtrade license](https://comtrade.un.org/en/license-agreement). No provider datasets are bundled.
