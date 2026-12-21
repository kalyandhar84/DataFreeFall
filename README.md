# DataFreeFall

[![Tests](https://github.com/kalyandhar84/DataFreeFall/actions/workflows/test.yml/badge.svg)](https://github.com/kalyandhar84/DataFreeFall/actions/workflows/test.yml)

Query manufacturing, material handling and freight data from Python, REST or an MCP client. Version **0.1.0** provides ten read-only connectors. Each covers one dataset or query type. No LLM subscription or database is required.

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

All input values are strings. The six anonymous examples returned records during release testing. The other four were checked with simulated responses only.

| Source and provider documentation | Example parameters | Access |
|---|---|---|
| [worldbank](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api-documentation) · manufacturing value added | `{"country":"USA","year":"2022"}` | Anonymous |
| [fred](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) · latest observations | `{"series":"IPMAN"}` | FRED_API_KEY |
| [comtrade](https://comtradeplus.un.org/) · annual import preview | `{"reporter":"842","year":"2023","hs":"842710"}` | Anonymous preview |
| [eurostat](https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-introduction) · manufacturing index, unadjusted | `{"geo":"DE","year":"2023"}` | Anonymous |
| [census](https://api.census.gov/data/timeseries/intltrade/imports/hs/examples.html) · monthly US general imports | `{"month":"2024-01","hs":"842710"}` | CENSUS_API_KEY |
| [bls](https://www.bls.gov/developers/api_signature.htm) · recent labor series | `{"series":"CES3000000001"}` | Anonymous |
| [unido](https://stat.unido.org/unido-statistics-portal-api) · competitive industrial performance | `{"country":"USA","year":"2022"}` | Anonymous |
| [eia](https://www.eia.gov/opendata/) · monthly industrial electricity prices | `{"state":"IN"}` | EIA_API_KEY |
| [sec](https://www.sec.gov/developer) · recent company filings | `{"cik":"0000037996"}` | SEC_USER_AGENT with organization and monitored email |
| [bts](https://data.bts.gov/Research-and-Statistics/Border-Crossing-Entry-Data/keg4-3bc2) · inbound truck crossings | `{"port":"2402"}` | Anonymous |

Use provider-specific codes. Comtrade uses reporter codes such as 842 for the US. World Bank and UNIDO use ISO3. Census covers trade in this release. Domestic orders and shipments are on the [roadmap](ROADMAP.md).

## REST contract

- `GET /health` reports process version and connector count. It does not probe providers.
- `GET /v1/sources` returns the catalog and required parameter examples.
- `GET /v1/equipment` lists selected HS codes.
- `POST /v1/query/{source}?limit=10` takes the example object directly as JSON. Limit is 1–100. Unknown parameters and missing configuration return 400, malformed types 422 and provider failures 502.
- `GET /openapi.json` provides the machine-readable schema.

Results include source, base endpoint, parameters, description, UTC retrieval time, cache flag and records. Field names and units vary by provider. The first page may be incomplete. Empty records and nulls must not be interpreted as zero. The process keeps up to 128 queries in memory for five minutes. Quotas still apply.

## Docker

```sh
docker build -t datafreefall:0.1.0 .
docker run --rm -p 127.0.0.1:8000:8000 datafreefall:0.1.0
```

Use locally. REST has no authentication. Add access controls, TLS and quota enforcement before sharing. Treat provider text as untrusted data. Avoid HTTP debug logs because providers may use keys in URLs.

## Development and licensing

Run `python -m unittest -v` after installing. The suite uses simulated upstreams and launches an MCP subprocess. See [Contributing](CONTRIBUTING.md).

[Apache 2.0](LICENSE) covers the code. Provider terms govern data access, retention, commercial use and redistribution. Review them before use, especially the [UN Comtrade license](https://comtrade.un.org/en/license-agreement). No provider datasets are bundled.
