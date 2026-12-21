import os
import sys
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import datafreefall as f

FIXTURES = {
    "worldbank": [{}, [{"value": 1}]],
    "fred": {"observations": [{"value": "1"}]},
    "comtrade": {"data": [{"primaryValue": 1}]},
    "eurostat": {"value": {"0": 1}},
    "census": [["GEN_VAL_MO"], ["1"]],
    "bls": {
        "status": "REQUEST_SUCCEEDED",
        "Results": {"series": [{"data": [{"value": "1"}]}]},
    },
    "unido": {"data": [{"c": "cip", "p": "2022", "v": 1}]},
    "eia": {"response": {"data": [{"price": "1"}]}},
    "sec": {"filings": {"recent": {"form": ["10-K", "8-K"]}}},
    "bts": [{"value": "1"}],
}


class Gateway(unittest.TestCase):
    def setUp(self):
        f._cache.clear()
        self.client = TestClient(f.app)

    def test_connectors(self):
        self.assertEqual(set(f.SOURCES), set(FIXTURES))
        for name, spec in f.SOURCES.items():

            def fake(request):
                if request.url.path.endswith("/getDataset/CIP"):
                    return httpx.Response(
                        200, json={"id": 9, "countries": [{"iso3": "USA", "c": "840"}]}
                    )
                return httpx.Response(200, json=FIXTURES[name])

            with (
                self.subTest(source=name),
                patch.dict(os.environ, {spec["requires"] or "TEST": "dummy"}),
                patch.object(
                    f.httpx,
                    "Client",
                    return_value=httpx.Client(transport=httpx.MockTransport(fake)),
                ),
            ):
                url = f"/v1/query/{name}?limit=1"
                result = self.client.post(url, json=spec["example"]).json()
                self.assertEqual(len(result["records"]), 1)
                self.assertFalse(result["cached"])
                self.assertTrue(f.query(name, spec["example"], 1)["cached"])
                self.assertNotIn("dummy", str(result))

    def test_errors(self):
        self.assertEqual(
            self.client.post("/v1/query/bls", json={"series": "../"}).status_code, 400
        )
        with patch.dict(os.environ, {"FRED_API_KEY": ""}):
            self.assertEqual(
                self.client.post(
                    "/v1/query/fred", json={"series": "IPMAN"}
                ).status_code,
                400,
            )
        with (
            patch.dict(os.environ, {"FRED_API_KEY": "dummy"}),
            patch.object(
                f.httpx,
                "Client",
                return_value=httpx.Client(
                    transport=httpx.MockTransport(lambda request: httpx.Response(429))
                ),
            ),
        ):
            r = self.client.post("/v1/query/fred", json={"series": "IPMAN"})
            self.assertEqual(r.status_code, 502)
            self.assertNotIn("dummy", r.text)


class Protocol(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        config = StdioServerParameters(
            command=sys.executable, args=["-m", "datafreefall", "mcp"]
        )
        async with stdio_client(config) as streams, ClientSession(*streams) as session:
            await session.initialize()
            self.assertEqual(
                {t.name for t in (await session.list_tools()).tools},
                {"list_sources", "equipment_codes", "query"},
            )
            result = await session.call_tool("list_sources", {})
            self.assertIn("worldbank", result.content[0].text)
