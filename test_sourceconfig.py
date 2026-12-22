import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import datafreefall as f
import intelligence
import sourceconfig


class SourceSettings(unittest.TestCase):
    def configure(self, settings):
        return sourceconfig.configure(
            f.SOURCES, settings, f.source, intelligence.FRED, intelligence.PDFS
        )

    def test_template(self):
        template = Path(__file__).with_name("sourceconfig.env.example")
        with patch.dict(os.environ, {"DFF_CONFIG": str(template)}, clear=True):
            settings = sourceconfig.read_settings()
            catalog, _, _ = self.configure(settings)
            self.assertEqual(set(catalog), set(f.SOURCES))
            for spec in catalog.values():
                if spec["requires"]:
                    self.assertEqual(settings[spec["requires"]], "")

    def test_file_precedence_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "sourceconfig.env"
            with patch.dict(os.environ, {"DFF_CONFIG": str(file)}, clear=True):
                with self.assertRaises(FileNotFoundError):
                    sourceconfig.read_settings()
                file.write_text(
                    "FRED_API_KEY='file#value'\nDFF_ENABLED=orders,trade\n",
                    encoding="utf-8-sig",
                )
                settings = sourceconfig.read_settings()
                self.assertEqual(
                    sourceconfig.setting(settings, "FRED_API_KEY"), "file#value"
                )
                os.environ["FRED_API_KEY"] = "override"
                self.assertEqual(
                    sourceconfig.setting(settings, "FRED_API_KEY"), "override"
                )
                os.environ["DFF_DISABLED"] = "trade"
                self.assertEqual(set(self.configure(settings)[0]), {"orders"})
                del os.environ["DFF_DISABLED"]
                for bad in ["DFF_ENABLED=trade\nDFF_ENABLED=orders", "bad setting"]:
                    file.write_text(bad)
                    with self.assertRaises(ValueError):
                        sourceconfig.read_settings()
                for bad in [
                    {"DFF_ENABLED": "typo"},
                    {"DFF_DISABLED": "typo"},
                    {"DFF_FRED_SERIES": "https://example.com"},
                    {"OTHER": "x"},
                ]:
                    with self.assertRaises(ValueError):
                        self.configure(bad)

    def test_restricted_catalog(self):
        active, custom, reports = self.configure(
            {
                "DFF_ENABLED": "report_page,kion_annual,fred_unrate",
                "DFF_FRED_SERIES": "UNRATE",
            }
        )
        self.assertEqual(reports, ["kion_annual"])
        self.assertEqual(active["report_page"]["example"]["report"], "kion_annual")
        self.assertFalse(self.configure({"DFF_ENABLED": "report_page"})[0])
        self.assertFalse(self.configure({"DFF_ENABLED": ""})[0])

        def respond(request):
            self.assertEqual(
                str(request.url),
                "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE",
            )
            return httpx.Response(200, text="observation_date,UNRATE\n2025-01-01,4.1")

        with (
            patch.multiple(f, SOURCES=active, _custom=custom, _cache={}),
            patch.dict(f.PATTERNS, report="|".join(reports)),
            TestClient(f.app) as client,
            patch.object(
                f.httpx,
                "Client",
                return_value=httpx.Client(transport=httpx.MockTransport(respond)),
            ),
        ):
            self.assertEqual(f.health()["sources"], 3)
            self.assertNotIn("orders", f.list_sources())
            self.assertEqual(
                client.post(
                    "/v1/query/orders", json={"industry": "All manufacturing"}
                ).status_code,
                400,
            )
            with self.assertRaises(ValueError):
                f.query(
                    "report_page", {"report": "toyota_annual", "item": "1", "page": "1"}
                )
            result = f.query("fred_unrate", {})
            self.assertEqual(result["records"][0]["value"], 4.1)
            self.assertEqual(result["freshness"]["latest_period"], "2025-01-01")
