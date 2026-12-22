import io
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx
import openpyxl
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import datafreefall as f
import industrial

REPORTS = {
    "ita": "/press.pdf",
    "hyster_annual": "/HY-2025-Annual-Report.pdf",
    "hyster_earnings": "/2026-01-01-HYSTER-YALE-ANNOUNCES-Q1-RESULTS",
    "toyota_annual": "../../item/2025_annual_financial_report_E.pdf",
    "toyota_earnings": "../../item/2026_4Q_summary_E.pdf",
    "kion_annual": "/2025-Q4_Annual_Report_KION_Group.pdf",
    "kion_earnings": "/KION_Press-Release_Q1-2026.pdf",
    "jungheinrich_annual": "https://media-live2.prod.scw.jungheinrichcloud.com/download-gb2025-data.pdf",
}
FIXTURES = {
    "trade_monthly": {"data": [{"primaryValue": 1}]},
    **REPORTS,
    "crown_news": "<urlset><url><loc>https://www.crown.com/en-us/newsroom/articles/corporate-news/award.html</loc></url></urlset>",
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


FIXTURES.update({k: [{}, [{"value": 1}]] for k in industrial.WB})
FIXTURES.update({k: {"size": [1], "value": {"0": 1}} for k in industrial.EU})
FIXTURES.update({k: None for k in industrial.M3})
FIXTURES.update(
    dict(
        naics=None,
        metals=None,
        patent=None,
        osha=None,
        trade={"data": [{"qty": 1}]},
        financials={"units": {"USD": [{"filed": "2025-01-01"}]}},
        awards={"results": [{"Award ID": "123"}]},
        freight=[{"date": "2024"}],
        crossref={"message": {"items": [{"title": ["Safety"]}]}},
        openalex={"results": [{"title": "Robots"}]},
        datacite={
            "data": [{"id": "doi", "attributes": {"titles": [], "url": "example"}}]
        },
    )
)


def sheet(name):
    book = openpyxl.Workbook()
    ws = book.active
    if name == "naics":
        ws.append([333924, "Industrial trucks", "Description"])
    else:
        ws["A2"] = f"Table {industrial.M3[name]}."
        ws["C5"] = "Seasonally Adjusted"
        ws["C8"] = "Jan."
        ws["C9"] = 2025
        ws["A12"] = "All manufacturing"
        ws["C12"] = 100
        ws["E12"] = 80
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


class Gateway(unittest.TestCase):
    def setUp(self):
        f._cache.clear()
        self.client = TestClient(f.app)

    def test_connectors(self):
        self.assertEqual(set(f.SOURCES) - set(f.INTEL), set(FIXTURES))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        csv_path = os.path.join(folder.name, "injuries.csv")
        with open(csv_path, "w") as fp:
            print("EventDate,Final Narrative", file=fp)
            print("2024,Forklift incident", file=fp)
        for name, fixture in FIXTURES.items():
            spec = f.SOURCES[name]

            def fake(request, name=name, fixture=fixture):
                if name in REPORTS:
                    return httpx.Response(
                        200, text=f'<a href="{REPORTS[name]}">PDF</a>'
                    )
                if name == "crown_news":
                    return httpx.Response(200, text=fixture)
                if name in industrial.M3 or name == "naics":
                    return httpx.Response(200, content=sheet(name))
                if name == "patent":
                    return httpx.Response(200, text="<title>Forklift</title>")
                if name == "metals":
                    return httpx.Response(200, content=b"pdf")
                if request.url.path.endswith("/getDataset/CIP"):
                    return httpx.Response(
                        200, json={"id": 9, "countries": [{"iso3": "USA", "c": "840"}]}
                    )
                return httpx.Response(200, json=fixture)

            with (
                self.subTest(source=name),
                patch.object(industrial.pypdf, "PdfReader") as reader,
                patch.dict(
                    os.environ,
                    {
                        spec["requires"] or "TEST": csv_path
                        if name == "osha"
                        else "dummy"
                    },
                ),
                patch.object(
                    f.httpx,
                    "Client",
                    return_value=httpx.Client(transport=httpx.MockTransport(fake)),
                ),
            ):
                reader.return_value.pages[
                    0
                ].extract_text.return_value = "dollars per metric ton2 1 2 3 4 5"
                url = f"/v1/query/{name}?limit=1"
                result = self.client.post(url, json=spec["example"]).json()
                self.assertEqual(len(result["records"]), 1)
                self.assertFalse(result["cached"])
                self.assertTrue(f.query(name, spec["example"], 1)["cached"])
                self.assertNotIn("dummy", str(result))

    def test_disclosures(self):
        link = REPORTS["toyota_earnings"]
        page = f'<a href="{link}">PDF</a>' * 2
        page += '<a href="https://example.org/2025_1Q_summary_E.pdf">Other</a>'
        rows = industrial.disclosures("toyota_earnings", page)
        self.assertEqual(
            [r["url"] for r in rows],
            ["https://www.toyota-industries.com/company/item/2026_4Q_summary_E.pdf"],
        )
        for name in industrial.DISCLOSURES:
            with self.assertRaises(ValueError):
                industrial.disclosures(name, "<html>")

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
