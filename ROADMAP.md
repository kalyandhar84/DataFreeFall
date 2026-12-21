# DataFreeFall roadmap

## 0.1.0 · Initial release
- Ten read-only integrations, a small HS equipment reference and shared Python, REST and MCP interfaces.
- Local cache, provider attribution, Docker recipe and offline CI.

## 0.1.x · Reliability
- Verify FRED, Census, EIA and SEC against live accounts with opt-in tests.
- Track endpoint changes, quota signals and empty responses. Add bounded retries for transient failures and per-provider throttling.
- Publish a compatibility matrix for clients and operating systems.

## 0.2 · Material handling
- Add Census manufacturers' shipments, inventories and orders, bilateral exports and quantity metadata.
- Map HS revisions to equipment terms and NAICS industries with explicit scope notes.
- Add pagination and comparable observations with units, currency, revision and quality flags.

## 0.3 · Industrial coverage
- Evaluate OSHA, USGS, patents, freight flows and national statistics agencies.
- Add connector contribution templates, automated catalog checks and source rights metadata.

Future milestones depend on public access, provider terms and contributor capacity. Propose changes through GitHub issues with a sample business question and source documentation.
