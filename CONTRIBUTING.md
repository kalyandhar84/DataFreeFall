# Contributing

Install with `python -m pip install -e .` and run `python -m unittest -v`.

For a new provider, include the official documentation, access terms, quota, a reproducible example and a description of units. Add a SOURCES entry, strict input patterns and an explicit fetch branch. Keep upstream hosts fixed. Never accept arbitrary URLs or user-provided credentials in tool arguments.

Add synthetic responses in test_datafreefall.py and test the REST call. Check the MCP catalog and document live verification separately. Do not commit keys, private contact details or provider data. Submit a pull request describing coverage and known limitations.
For industrial datasets update industrial.py, the examples in SOURCES.md and offline fixtures. Run python smoke.py separately for opt-in public checks.
