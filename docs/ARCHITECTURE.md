# DataFreeFall architecture and operations guide

**Baseline** · v0.3.0 with source configuration from [f1058db](https://github.com/kalyandhar84/DataFreeFall/commit/f1058db). The configuration update followed the v0.3.0 tag. Use a checkout containing that commit for the features described here.

DataFreeFall retrieves industrial data on demand. An AI client chooses an enabled query, the server validates the arguments and calls a provider, and the client analyzes the records. The default catalog has **60 built-in queries** across multiple providers. **49 need no provider setup** and **11 require a setting**. These totals describe the baseline catalog. Check the running server for its active subset.

| I need to… | Start here |
|---|---|
| Understand system boundaries | [System architecture](#system-architecture) |
| Trace a real question from prompt to chart | [Source selection and data flow](#source-selection-and-data-flow) |
| Understand dates, caching or missing records | [Response contract](#response-contract) |
| Find configuration files or keys | [Configuration and storage](#configuration-and-storage) |
| Enable, add or remove a source | [Source administration](#source-administration) |
| Integrate a new API | [Adapter development](#adapter-development) |
| Run, deploy, test or recover the service | [Deployment and operations](#deployment-and-operations) |
| Discuss future integration | [Proposed enterprise architecture](#proposed-enterprise-architecture) |
| Look up a source ID, endpoint or request body | [Complete connector catalog](#complete-connector-catalog) |

## System architecture

```mermaid
flowchart TB
    Web["ChatGPT Web"] -->|HTTPS and bearer key| Guard
    subgraph Remote["Private Azure App Service deployment"]
        Guard["Authentication wrapper"] --> RemoteMCP["FastMCP /mcp"]
        RemoteMCP --> CloudQ["Query engine in Azure"]
        CloudSettings["App settings and packaged defaults"] --> CloudQ
        CloudQ <--> CloudCache["Process cache"]
    end
    subgraph Workstation["Local installation"]
        Agent["Codex or another MCP client"] -->|stdio or loopback HTTP| LocalMCP["FastMCP"]
        App["Local application"] --> REST["FastAPI REST"]
        Script["Python caller"] --> LocalQ["Local query engine"]
        LocalMCP --> LocalQ
        REST --> LocalQ
        LocalSettings["sourceconfig.env and environment"] --> LocalQ
        LocalQ <--> LocalCache["Process cache"]
    end
    CloudQ --> External["Provider APIs and official documents"]
    LocalQ --> External
    LocalQ --> LocalFile["Optional local OSHA CSV"]
```

The two engines run the same Python query logic in separate processes. They do not share files, credentials or cached responses. A local configuration edit cannot change the Azure catalog. An Azure worker can read an OSHA file only if the file is provisioned on that worker or a mounted path.

The private Azure deployment uses a separate authentication wrapper around Streamable HTTP MCP. The repository's default Docker image starts the REST service. It does **not** include that private wrapper. Do not expose the local servers directly to the internet.

### Interfaces

| Operation | MCP tool | Local REST | Python |
|---|---|---|---|
| Discover active IDs, parameters and setup | `list_sources` | `GET /v1/sources` | `list_sources()` |
| Look up the selected HS codes | `equipment_codes` | `GET /v1/equipment` | `equipment_codes()` |
| Retrieve one provider result | `query` | `POST /v1/query/{source}?limit=10` | `query(source, params, limit=10)` |
| Inspect version and active count | Use discovery and a query | `GET /health` | `health()` |

All three MCP tools carry read-only annotations. The local HTTP MCP URL is `http://127.0.0.1:8765/mcp`. REST listens at `http://127.0.0.1:8000`. The Azure wrapper serves authenticated MCP at `https://<app-host>/mcp`. The REST paths above are not routes on that private endpoint.

### Code ownership

| File | Responsibility |
|---|---|
| [datafreefall.py](../datafreefall.py) | Registers interfaces, merges catalogs, validates requests, checks credentials, dispatches calls, handles cache and errors. |
| [industrial.py](../industrial.py) | Handles trade, industrial statistics, spreadsheets, official document indexes, research, contracts and local CSV data. |
| [intelligence.py](../intelligence.py) | Handles additional market series, PDFs, news, alerts, tariff data and registered APIs. |
| [sourceconfig.py](../sourceconfig.py) | Reads settings, adds FRED series, filters the catalog and restricts PDF indexes. |
| [freshness.py](../freshness.py) | Extracts dates and provider flags and evaluates age for returned records. |
| [pyproject.toml](../pyproject.toml), [Dockerfile](../Dockerfile) | Define package dependencies, CLI entry point and container startup. |
| [smoke.py](../smoke.py), [check_mcp.py](../check_mcp.py) | Exercise public provider examples and a local HTTP MCP session respectively. |

## Source selection and data flow

**The client selects the source ID.** MCP exposes the tools and transports requests. The server does not infer the best provider from a natural-language question or silently substitute another trade dataset. An application can use the same IDs without an LLM.

> Compare US electric forklift imports from China, Japan, Germany, Canada, Mexico, South Korea and Italy from 2020 through the latest complete year. Show annual values, supplier rankings and changes.

```mermaid
sequenceDiagram
    actor User
    participant Client as AI client
    participant Server as DataFreeFall
    participant Cache as Process cache
    participant UN as UN Comtrade
    User->>Client: Compare seven suppliers by year
    Client->>Server: list_sources and equipment_codes
    Server-->>Client: Active IDs, examples and HS codes
    loop Each requested year and partner
        Client->>Server: query with source trade
        Server->>Server: Check ID, keys, patterns, limit and setup
        alt Invalid or disabled
            Server-->>Client: Error before provider access
        else Valid
            Server->>Cache: Look up source, parameters and limit
            alt Cache hit under 300 seconds
                Cache-->>Server: Original result
            else Cache miss
                Server->>UN: Request annual imports for HS 842710
                UN-->>Server: Trade observations
                Server->>Server: Limit records and assess freshness
                Server->>Cache: Store successful result
            end
            Server-->>Client: Records, endpoint, dates and cache flag
        end
    end
    Client->>Client: Check coverage, aggregate and chart
    Client-->>User: Dashboard with source and period
```

### Choosing among overlapping sources

| Question | Choose | Selection rule |
|---|---|---|
| Total US imports from the world by year | `comtrade` | Uses the world partner. Use this denominator for a worldwide share. |
| Annual imports from a named country | `trade` | Uses reporter, partner, year, HS code and direction. |
| Same comparison by month | `trade_monthly` | Uses a month and UN country codes. The adapter removes the hyphen before sending the period. |
| Monthly US general imports | `census` or `monthly_trade` | The second adds a partner using US Schedule C codes. Both need a Census key. |
| Supplier company sales | Official company reports | Country trade values cannot establish brand sales. Check geography, segment and fiscal period. |

The equipment helper covers 8426 (cranes), 8427 (lifting trucks), 8428 (other handling equipment), 842710 (electric self-propelled lifting trucks), 842720 (other self-propelled lifting trucks) and 842790 (other lifting trucks). The electric category includes qualifying works trucks beyond forklifts.

### One request in the seven-country comparison

Use this JSON as the arguments to MCP `query`. All parameter values are strings. The outer limit is an integer from 1 to 100.

```json
{
  "source": "trade",
  "params": {
    "reporter": "842",
    "partner": "156",
    "hs": "842710",
    "year": "2024",
    "flow": "M"
  },
  "limit": 1
}
```

The reporter is the US. `M` means imports and `X` means exports. Partner codes are China 156, Japan 392, Germany 276, Canada 124, Mexico 484, South Korea 410 and Italy 380. Use the reporter's perspective consistently.

For six years and seven partners, expect 42 country-year combinations. Check each combination for an observation and duplicates. A missing record is not zero. Confirm the latest common complete period before ranking suppliers. Use `primaryValue` for USD and verify quantity units before computing a per-truck average. Label a seven-supplier denominator explicitly. The client calculates shares and growth and draws charts.

## Response contract

A successful response contains the following fields. The inner records retain provider-specific names and units.

| Field | Meaning |
|---|---|
| `source`, `description`, `params` | Query ID, catalog description and the caller's validated input. |
| `endpoint`, `version` | Provider base or document index and application version. For a document, use the record URL for attribution. |
| `records` | At most the requested limit. The returned sample may omit later pages or periods. |
| `retrieved_at`, `cached` | Original UTC retrieval timestamp and whether this call reused the response. |
| `freshness` | Cadence, latest period and publication, age basis, days, threshold, status, as-of date and provider flags. |

### Cache, timing and quality

- The cache key combines source, sorted parameter pairs and limit. A process keeps up to 128 entries for 300 seconds. A hit preserves the original retrieval timestamp and freshness evaluation. A restart clears memory. There is no shared database or scheduled ingestion job.
- The HTTP client uses a 35-second default timeout with adapter-specific overrides. Comtrade requests are spaced at least five seconds apart per process. SEC requests use a separate 0.2-second interval. Upstream quotas still apply across workers.
- Freshness examines the returned sample after limiting. It uses the newest period end first, then available publication, filing or indexing dates. For some period-filtered requests, the requested period supplies the date when the response is nonempty. A recent retrieval alone does not establish current coverage.
- The warning thresholds are 21 days for weekly, 90 for monthly and 550 for annual observations. They are application heuristics. Historical data can correctly trigger a warning.

| Status | How to interpret it |
|---|---|
| `within_threshold` or `older_than_threshold` | Compare the observed age to the configured cadence threshold. |
| `period_not_closed` | The selected reporting period ends after the evaluation date. |
| `dated` | A date exists without an applicable threshold. |
| `unknown` | No supported date could be extracted. Inspect the original record. |
| `no_records` | The provider returned no matching rows. An empty active-alert response may be valid. |

Check `provider_flags` for estimates, preliminary figures or revisions. An empty list does not certify final data. News may use Google News RSS if GDELT fails. Verify headlines with the publisher. The BTS `port_teu` archive ends in October 2022. Port headlines do not supply current volume measurements.

## Configuration and storage

```mermaid
flowchart TD
    Path{"DFF_CONFIG set?"} -->|Yes| Explicit["Read specified file"]
    Path -->|No| Default["Read sourceconfig.env in working directory if present"]
    Explicit --> Merge["Apply environment overrides per key"]
    Default --> Merge
    Built["Built-in catalog and patterns"] --> Merge
    Merge --> Extra["Register DFF_FRED_SERIES"]
    Extra --> Include["Select DFF_ENABLED"]
    Include --> Exclude["Subtract DFF_DISABLED"]
    Exclude --> PDFs["Restrict report_page to enabled PDF indexes"]
    PDFs --> Active["Active catalog for this process"]
    Active --> Tools["MCP, REST and Python"]
```

| Location | Owner and contents |
|---|---|
| [sourceconfig.env.example](../sourceconfig.env.example) | Maintainers publish the template, supported IDs and blank credential fields. |
| `sourceconfig.env` | Operator-owned, Git-ignored file in the **server working directory**. The loader does not search parent directories. |
| `DFF_CONFIG` | Set this in the server's launch environment to use a different file. Prefer an absolute path for desktop MCP clients. A missing explicit file fails startup. |
| Process environment | Overrides individual file settings, even with empty values. Keep secrets out of prompts, source control, CLI history and screenshots. |
| Azure App Service | The private deployment contains nonsecret defaults. Set overrides under **App Service → Settings → Environment variables → App settings**. Apply and restart the target app. Do not point Azure to a laptop path. |
| Docker | Mount a read-only file and set `DFF_CONFIG` to its path inside the container. Keep secrets out of the image. |
| Client connection | Store the bearer credential in the client's private connection settings. The separate private wrapper reads `DF_KEY_HASH` from App Service. Do not put this wrapper setting in the source file. |

The catalog loads on import. Restart every affected worker after edits. Without a file or overrides the server enables all built-ins. Duplicate file keys, malformed entries, unsupported file settings and unknown selection IDs can prevent startup. File contents do not populate arbitrary process variables.

### Provider settings

| Setting | Queries | What the operator supplies |
|---|---|---|
| `CENSUS_API_KEY` | census, monthly_trade | [Census API key](https://api.census.gov/data/key_signup.html) |
| `FRED_API_KEY` | fred | [FRED API key](https://fred.stlouisfed.org/docs/api/api_key.html) for the general observations API |
| `EIA_API_KEY` | eia | [EIA registration](https://www.eia.gov/opendata/register.php) for industrial electricity |
| `SEC_USER_AGENT` | sec, financials | Organization and monitored contact email for SEC requests |
| `DATAWEB_TOKEN` | dataweb | [USITC token](https://www.usitc.gov/applications/dataweb/api/dataweb_query_api.html) and a saved query named `DataFreeFall`. The adapter reads its first measure. |
| `SAM_API_KEY` | opportunities | [SAM.gov API key](https://open.gsa.gov/api/get-opportunities-public-api/) |
| `USPTO_API_KEY` | uspto | [USPTO Open Data Portal key](https://data.uspto.gov/) |
| `EPO_CLIENT` | epo | [EPO OPS](https://developers.epo.org/) consumer key and secret joined by a colon |
| `OSHA_CSV` | osha | Absolute server-side path to a readable CSV with a `Final Narrative` column. Review access before enabling it. |

An enabled connector can appear with `configured=false`. A true value indicates no setting is needed or a nonempty setting exists. It does not validate a token, a file or upstream availability.

## Source administration

### Start with a local file

From the checkout root in PowerShell, create the file once. Keep existing values when upgrading.

```powershell
if (!(Test-Path sourceconfig.env)) {
    Copy-Item sourceconfig.env.example sourceconfig.env
}
notepad .\sourceconfig.env
$env:DFF_CONFIG = (Resolve-Path .\sourceconfig.env).Path
```

The last command affects processes launched from that shell. A separately launched desktop client needs the variable in its own MCP server configuration. In Azure, enter each name and value separately instead of running the local commands.

### Select or remove existing sources

```dotenv
DFF_ENABLED=orders,shipments,trade_monthly,monthly_trade
DFF_DISABLED=shipments
DFF_FRED_SERIES=
```

This exposes orders and both monthly trade queries. Supply `CENSUS_API_KEY` to use `monthly_trade`. For access without a Census key use `trade_monthly` with UN partner codes.

- Use `DFF_ENABLED=*` for every registered source. A blank enabled list selects none. Use exact lowercase query IDs separated by commas.
- Exclusions win. To remove a built-in from use, add its ID to `DFF_DISABLED`. Restart and verify it disappears from discovery and a direct request fails before reaching the provider.
- Disabling a query does not block other queries that use the same provider. Review every related ID when restricting a provider.
- `report_page` requires an enabled index from `toyota_annual`, `toyota_earnings`, `kion_annual`, `kion_earnings`, `jungheinrich_annual` or `hyster_annual`. With no eligible index the reader disappears. Select a 1-based item and page and verify the returned URL. The reader caps PDF size at 24 MiB and text at 10,000 characters per page. It does not perform OCR.

### Add a FRED series without deploying code

```dotenv
DFF_ENABLED=*
DFF_DISABLED=
DFF_FRED_SERIES=UNRATE,INDPRO
```

This example assumes an unrestricted catalog. Preserve existing exclusions in a restricted environment. The loader registers `fred_unrate` and `fred_indpro` using a fixed FRED CSV endpoint. If using an explicit enabled list, include the generated IDs. Series codes accept 1–60 letters, digits or underscores. Do not repeat codes or enter URLs.

1. Restart the server and check `list_sources`. With the baseline and both additions, expect 62 entries.
2. Call `query` with `{"source":"fred_unrate","params":{},"limit":1}`. Inspect the series, date and value.
3. To undo the change, remove the codes and any references to their generated IDs in both selection lists. Restore prior values and restart.

The deployment acceptance test added only UNRATE. The catalog changed from 60 to 61 and back to 60 after cleanup. That test verified startup configuration and removal through the Web MCP client.

## Adapter development

A provider with a new protocol, host, authentication scheme or response layout needs a reviewed adapter. Adding an arbitrary URL to the environment file is unsupported.

```mermaid
flowchart LR
    A{"Existing query?"} -->|Yes| B["Set access and provider settings"]
    A -->|No| C{"FRED CSV series?"}
    C -->|Yes| D["Add series code"]
    C -->|No| E["Implement adapter and tests"]
    E --> F["Deploy updated package"]
    F --> B
    D --> G["Restart and verify"]
    B --> G
```

1. **Define the contract.** Document the provider's terms, quotas, units, cadence, missing values and a reproducible request in [SOURCES.md](../SOURCES.md). Review whether data may be sent to the client.
2. **Register an ID.** Add an entry to `industrial.catalog` or `intelligence.catalog` using `source(description, endpoint, example, requires)`. Use a fixed HTTPS endpoint. The example's keys define the exact request shape. Supply the credential setting name only when needed.
3. **Validate inputs.** Define strict string patterns for new keys. The merged `PATTERNS` mapping is shared. Avoid changing a key used by another source. Do not accept credentials or arbitrary URLs in tool arguments.
4. **Implement retrieval.** Add a branch in the corresponding `fetch` function. Use the supplied client, confine credentials to the intended host, handle empty results, validate provider responses and return a list of dictionaries. Preserve dates, units and original document links.
5. **Add freshness and setup.** Update `freshness.py` for new date fields and frequency. Update the template with the ID and blank credential field. The loader recognizes settings declared through the catalog's `requires` property.
6. **Test and package.** Extend [core tests](../test_datafreefall.py), [adapter tests](../test_intelligence.py) or [configuration tests](../test_sourceconfig.py). Cover invalid parameters, missing configuration, malformed responses, access filters and sample success. For a new module update package metadata, Docker inputs, the Docker allowlist and private deployment bundle.
7. **Roll out.** Deploy support before referencing a new ID in an explicit allowlist. Test with a narrow scope and one provider request. For permanent removal, first remove references in deployed settings, then retire code and update tests and docs.

## Deployment and operations

### Local setup

Use Python 3.11 or newer. Run these commands from a checkout containing the configuration update.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest -v
```

Run the regression suite with the default catalog. Pick one launch mode per process.

| Command | Purpose |
|---|---|
| `python -m datafreefall mcp` | Local stdio server launched by the MCP client |
| `python -m datafreefall http` | Loopback Streamable HTTP MCP |
| `python -m datafreefall rest` | Loopback FastAPI service |
| `python check_mcp.py` | Check a running local HTTP MCP server with NAICS enabled |
| `python smoke.py` | Contact enabled public examples. This uses third-party quotas. |

With REST running, use a second PowerShell window. The request body contains only the parameters because the path supplies the source.

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/v1/sources"
$body = @{reporter='842'; partner='156'; hs='842710'; year='2024'; flow='M'}
Invoke-RestMethod -Method Post -Uri "$base/v1/query/trade?limit=1" -ContentType 'application/json' -Body ($body | ConvertTo-Json)
```

The equivalent direct Python call bypasses HTTP but uses the same validation and cache.

```python
from datafreefall import query

params = dict(reporter="842", partner="156", hs="842710", year="2024", flow="M")
result = query("trade", params, limit=1)
print(result["freshness"], result["records"])
```

### Private Azure deployment

The reference installation uses a Linux App Service running Python 3.12. The private deployment package adds `cloud.py` and runtime requirements to the four application modules and `sourceconfig.py`. This wrapper and its deployment settings are managed outside the public repository. A checkout alone does not reproduce the private endpoint.

1. Confirm the approved subscription, resource group and app. Record the current package and setting names for rollback. For settings-only changes skip the package build.
2. For code changes, package only reviewed modules, the authenticated wrapper, nonsecret defaults and pinned or reviewed dependencies including python-dotenv. Verify the wrapper rejects missing and invalid credentials before deploying.
3. Deploy the approved ZIP to the existing App Service. Preserve the authentication verifier and HTTPS-only configuration. The wrapper runs as `cloud:app` under Uvicorn on port 8000. Apply source overrides in App settings and restart.
4. Confirm anonymous and invalid-key MCP requests both return HTTP 401. Using the existing authorized connection, check `list_sources`, `equipment_codes` and one representative query. Verify required exclusions with a direct negative test.
5. Keep client sharing private and review its audience separately. The public HTTPS address is reachable over the internet. Anyone with the valid bearer key can use the server. Rotate exposed credentials and update the client through its secure credential settings.

Source filtering applies to the entire process. It does not enforce per-user authorization. Treat external text, including PDF content, as untrusted data. Do not place credentials or provider records in logs, screenshots or release artifacts.

### Troubleshooting and rollback

| Symptom | Operator action |
|---|---|
| Startup fails | Check the working directory, explicit path, duplicates, spelling and references to removed IDs. Restore the previous file or App settings. |
| A source is missing | Compare local and remote catalogs. Check overrides, exclusions, required PDF indexes and whether every worker restarted. |
| Configured but unusable | Verify the key, quota, saved query or file permissions. Presence checking does not authenticate the provider. |
| Azure 401 | Check the client credential and expected verifier. Keep the authentication guard enabled. |
| REST 400 | Match the catalog's exact keys, string formats, source ID, limit and required settings. |
| REST 502 or MCP provider error | Check rate limits, response format, upstream status and timeouts. Retry with backoff. |
| Old results | Check period, provider flags, cache time and reporting cadence before retrying. |

For a configuration regression restore prior settings and restart. For a code regression redeploy the last verified authenticated ZIP with compatible settings. Recheck unauthorized denial, authorized discovery and a live read. Never fall back to an unauthenticated public REST endpoint.

## Proposed enterprise architecture

The following is a design proposal. The current private installation has no enterprise gateway, identity-based role enforcement or internal production connectors.

```mermaid
flowchart TD
    Clients["ChatGPT, Cursor, Copilot and approved agents"] --> Gateway["Azure API Management"]
    Identity["Microsoft Entra ID"] --> Gateway
    Gateway --> Policy["Validate user identity, role and source permissions"]
    Policy --> Service["DataFreeFall MCP and REST services"]
    Service --> Public["Public provider adapters"]
    Service --> Private["Approved internal adapters"]
    Private --> ERP["ERP"]
    Private --> MES["MES"]
    Private --> WMS["WMS"]
    Service --> Audit["Access and freshness monitoring"]
```

Before connecting internal systems, define data ownership, least-privilege identities, audit retention and row-level access rules. Enforce authorization before cache lookup and isolate cached results by security context. The existing shared cache key does not include user identity.

## Complete connector catalog

Each row represents a query, not a unique provider. Follow the ID link to its configured base endpoint. The example column contains the exact parameter object for REST or the MCP `params` field. Dates illustrate syntax and may be historical. A dash means no provider setting is required. The running catalog is authoritative for configured deployments.

### Manufacturing and labor

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`worldbank`](https://api.worldbank.org/v2/country) | Manufacturing value added, constant USD, ISO3 | `{"country":"USA","year":"2022"}` | — |
| [`unido`](https://stat.unido.org/portal/dataset) | Competitive Industrial Performance index, ISO3 | `{"country":"USA","year":"2022"}` | — |
| [`eurostat`](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_inpr_a) | Annual industrial production index, manufacturing | `{"geo":"DE","year":"2023"}` | — |
| [`production`](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_inpr_m) | Manufacturing production (2021=100, unadjusted) | `{"geo":"DE","month":"2024-01"}` | — |
| [`turnover`](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_intv_m) | Manufacturing turnover (2021=100, unadjusted) | `{"geo":"DE","month":"2024-01"}` | — |
| [`shipments`](https://www.census.gov/manufacturing/m3/prel/table1p.xlsx) | Census M3 shipments (seasonally adjusted USD millions) | `{"industry":"All manufacturing"}` | — |
| [`orders`](https://www.census.gov/manufacturing/m3/prel/table2p.xlsx) | Census M3 orders (seasonally adjusted USD millions) | `{"industry":"All manufacturing"}` | — |
| [`inventories`](https://www.census.gov/manufacturing/m3/prel/table4p.xlsx) | Census M3 inventories (seasonally adjusted USD millions) | `{"industry":"All manufacturing"}` | — |
| [`naics`](https://www.census.gov/naics/2022NAICS/2022_NAICS_Descriptions.xlsx) | US 2022 NAICS industry definition | `{"naics":"333924"}` | — |
| [`factory_output`](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IPMAN) | Federal Reserve manufacturing production index via FRED | `{}` | — |
| [`capacity`](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MCUMFN) | Federal Reserve manufacturing capacity utilization, percent via FRED | `{}` | — |
| [`bls`](https://api.bls.gov/publicAPI/v1/timeseries/data) | US labor series, recent history | `{"series":"CES3000000001"}` | — |
| [`employment`](https://api.worldbank.org/v2/country) | Industry share of employment (%), latest nonempty annual observations | `{"country":"USA"}` | — |
| [`ism`](https://www.ismworld.org/sitemap.xml) | ISM manufacturing PMI roundup links, no licensed index series | `{}` | — |
| [`ita`](https://www.indtrk.org/newsroom) | Industrial Truck Association official public newsroom documents, links only in publisher order | `{}` | — |
| [`mhi`](https://www.mhi.org/sitemap.xml) | MHI industry blog links | `{}` | — |

### Trade and tariffs

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`comtrade`](https://comtradeapi.un.org/public/v1/preview/C/A/HS) | Annual global imports by reporter (M49) and HS, preview | `{"reporter":"842","year":"2023","hs":"842710"}` | — |
| [`trade`](https://comtradeapi.un.org/public/v1/preview/C/A/HS) | Bilateral equipment trade, value and reported quantities, X export or M import | `{"reporter":"842","partner":"124","hs":"842710","year":"2023","flow":"X"}` | — |
| [`trade_monthly`](https://comtradeapi.un.org/public/v1/preview/C/M/HS) | UN Comtrade monthly bilateral equipment trade, preview, M import or X export | `{"reporter":"842","partner":"156","hs":"842710","month":"2025-01","flow":"M"}` | — |
| [`census`](https://api.census.gov/data/timeseries/intltrade/imports/hs) | US monthly general imports, HS, USD | `{"month":"2024-01","hs":"842710"}` | CENSUS_API_KEY |
| [`monthly_trade`](https://api.census.gov/data/timeseries/intltrade/imports/hs) | Census general imports, USD and first quantity by US Schedule C country code | `{"month":"2025-01","hs":"842710","country_code":"5700"}` | CENSUS_API_KEY |
| [`tariff`](https://hts.usitc.gov/reststop/search) | USITC HTS schedule by heading. Check applicable notes and additional duties. | `{"hs":"8427"}` | — |
| [`dataweb`](https://datawebws.usitc.gov/dataweb/api/v2) | USITC first measure from saved DataFreeFall report | `{}` | DATAWEB_TOKEN |
| [`hightech`](https://api.worldbank.org/v2/country) | High technology exports (current USD), latest nonempty annual observations | `{"country":"USA"}` | — |

### Transport and logistics

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`bts`](https://data.bts.gov/resource/keg4-3bc2.json) | Inbound truck crossings by US port and month | `{"port":"2402"}` | — |
| [`freight`](https://data.bts.gov/resource/crem-w557.json) | BTS monthly US freight transportation services index | `{}` | — |
| [`logistics`](https://api.worldbank.org/v2/country) | Logistics performance score, latest nonempty annual observations | `{"country":"USA"}` | — |
| [`ports`](https://api.worldbank.org/v2/country) | Container port traffic (TEU), latest nonempty annual observations | `{"country":"USA"}` | — |
| [`rail`](https://api.worldbank.org/v2/country) | Rail freight (million ton-km), latest nonempty annual observations | `{"country":"USA"}` | — |
| [`port_teu`](https://data.bts.gov/resource/rd72-aq8r.json) | BTS historical monthly container TEUs for Los Angeles and Long Beach, 2019-2022 | `{}` | — |
| [`port_news`](https://news.google.com/rss/search) | Los Angeles and Long Beach official press headlines via Google News RSS. Discovery only. | `{}` | — |

### Prices and energy

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`fred`](https://api.stlouisfed.org/fred/series/observations) | US economic series, latest observations | `{"series":"IPMAN"}` | FRED_API_KEY |
| [`truck_ppi`](https://fred.stlouisfed.org/graph/fredgraph.csv?id=PCU333924333924) | BLS industrial truck, tractor and stacker machinery PPI via FRED | `{}` | — |
| [`metals`](https://pubs.usgs.gov/periodicals/mcs2026) | USGS 2026 annual prices or steel mill PPI, 2021-25 | `{"material":"lithium"}` | — |
| [`diesel`](https://fred.stlouisfed.org/graph/fredgraph.csv?id=GASDESW) | EIA US diesel retail price, USD per gallon via FRED | `{}` | — |
| [`eia`](https://api.eia.gov/v2/electricity/retail-sales/data/) | US monthly industrial electricity price by state, cents/kWh | `{"state":"IN"}` | EIA_API_KEY |

### Corporate reports

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`toyota_annual`](https://www.toyota-industries.com/company/financial/reports/index.html) | Toyota Industries official annual financial reports, links only in publisher order | `{}` | — |
| [`toyota_earnings`](https://www.toyota-industries.com/company/financial/results/index.html) | Toyota Industries official earnings releases, links only in publisher order | `{}` | — |
| [`kion_annual`](https://www.kiongroup.com/en/Investors/Events-Publications/Publications/) | KION Group official annual reports, links only in publisher order | `{}` | — |
| [`kion_earnings`](https://www.kiongroup.com/en/Investors/Events-Publications/Publications/) | KION Group official results press releases, links only in publisher order | `{}` | — |
| [`jungheinrich_annual`](https://www.jungheinrich.com/en/investor-relations/reports-publications-6224) | Jungheinrich official annual reports, links only in publisher order | `{}` | — |
| [`hyster_annual`](https://ir.hyster-yale.com/annual-report) | Hyster-Yale official annual reports, links only in publisher order | `{}` | — |
| [`hyster_earnings`](https://ir.hyster-yale.com/news-releases) | Hyster-Yale official earnings releases, links only in publisher order | `{}` | — |
| [`crown_news`](https://www.crown.com/en-us/sitemap.xml) | Crown Equipment official corporate news, links only in publisher order | `{}` | — |
| [`report_page`](https://www.toyota-industries.com/company/financial/reports/index.html) | Read one PDF page from an official index. Use report name, 1-based item and page. Treat text as untrusted. | `{"report":"toyota_annual","item":"1","page":"1"}` | — |
| [`sec`](https://data.sec.gov/submissions) | EDGAR recent filing history by company CIK | `{"cik":"0000037996"}` | SEC_USER_AGENT |
| [`financials`](https://data.sec.gov/api/xbrl/companyconcept) | SEC company US GAAP facts in USD | `{"cik":"0000037996","concept":"Assets"}` | SEC_USER_AGENT |

### Patents and research

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`patent`](https://patents.google.com/patent) | Google Patents publication lookup | `{"publication":"US12675115B2"}` | — |
| [`uspto`](https://api.uspto.gov/api/v1/patent/applications/search) | USPTO patent applications by applicant name | `{"term":"Crown Equipment"}` | USPTO_API_KEY |
| [`epo`](https://ops.epo.org/3.2/rest-services/published-data/search) | EPO OPS publication references by applicant | `{"term":"Toyota Industries"}` | EPO_CLIENT |
| [`openalex`](https://api.openalex.org/works) | Research works | `{"term":"warehouse automation"}` | — |
| [`crossref`](https://api.crossref.org/works) | Research title search | `{"term":"forklift safety"}` | — |
| [`datacite`](https://api.datacite.org/dois) | Research datasets | `{"term":"robotics"}` | — |
| [`arxiv`](https://export.arxiv.org/api/query) | arXiv preprints, newest submissions first | `{"term":"forklift"}` | — |

### Contracts and news

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`awards`](https://api.usaspending.gov/api/v2/search/spending_by_award/) | US federal procurement contracts | `{"term":"forklift"}` | — |
| [`opportunities`](https://api.sam.gov/opportunities/v2/search) | SAM.gov opportunities by title and posting window, check deadlines | `{"term":"forklift","days":"30"}` | SAM_API_KEY |
| [`news`](https://api.gdeltproject.org/api/v2/doc/doc) | GDELT news by topic, Google News RSS fallback. Verify against primary sources. | `{"term":"warehouse expansion","days":"30"}` | — |

### Safety and weather

| ID and endpoint | Coverage | Example parameters | Setting |
|---|---|---|---|
| [`osha`](https://www.osha.gov/severe-injury-reports) | Federal severe injury CSV, narrative keyword filter | `{"term":"forklift"}` | OSHA_CSV |
| [`recalls`](https://www.saferproducts.gov/RestWebServices/Recall) | CPSC consumer recalls by product, not industrial incident coverage | `{"term":"battery"}` | — |
| [`alerts`](https://api.weather.gov/alerts/active) | NWS active alerts by US state | `{"area":"IN"}` | — |
