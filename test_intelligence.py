"""Offline contract tests for v0.3.0."""

import unittest
from datetime import date
from unittest.mock import patch

import httpx

import datafreefall as f
import freshness
import intelligence as intel


class IntelligenceTests(unittest.TestCase):
    def test_all_new_routes(self):
        examples = {
            "monthly_trade": [["GEN_VAL_MO"], ["10"]],
            "tariff": [{"htsno": "8427"}],
            "alerts": {"features": [{"properties": {"event": "Storm"}}]},
            "opportunities": {"opportunitiesData": [{"title": "Forklift"}]},
            "news": {"articles": [{"title": "Expansion"}]},
            "uspto": {
                "patentFileWrapperDataBag": [
                    {"applicationNumberText": "1", "applicationMetaData": {}}
                ]
            },
            "recalls": [{"Title": "Battery"}],
            "port_teu": [
                {"port": "1/1/2022", "los_angeles_ca": "5", "long_beach_ca": "8"}
            ],
        }

        def fake(request):
            path = request.url.path
            if name in intel.SERIES:
                code = intel.SERIES[name][0]
                return httpx.Response(
                    200, text=f"observation_date,{code}\n2023-01-01,10\n2023-02-01,."
                )
            if name in intel.DIRECTORIES:
                link = (
                    spec["endpoint"].split("sitemap")[0]
                    + "blog/pmi-reports-roundup-manufacturing"
                )
                return httpx.Response(
                    200, text=f"<urlset><url><loc>{link}</loc></url></urlset>"
                )
            if name == "report_page":
                return httpx.Response(
                    200,
                    content=b"%PDF"
                    if path.endswith(".pdf")
                    else b'<a href="/2026_1Q_summary_E.pdf">PDF</a>',
                )
            if name == "dataweb":
                if request.method == "GET":
                    return httpx.Response(
                        200, json={"list": [{"savedQueryName": "DataFreeFall"}]}
                    )
                table = {
                    "column_groups": [{"label": "USD"}],
                    "row_groups": [{"rowsNew": [{"rowEntries": [{"value": 12}]}]}],
                }
                return httpx.Response(200, json={"dto": {"tables": [table]}})
            if name == "epo":
                if request.method == "POST":
                    return httpx.Response(200, json={"access_token": "fixture"})
                return httpx.Response(
                    200,
                    text="<r><publication-reference><document-id><country>US</country></document-id></publication-reference></r>",
                )
            if name == "arxiv":
                return httpx.Response(
                    200, text="<feed><entry><title>Research</title></entry></feed>"
                )
            if name == "port_news":
                return httpx.Response(
                    200,
                    text="<rss><channel><item><title>LA</title><pubDate>Tue, 01 Oct 2024 00:00:00 GMT</pubDate></item></channel></rss>",
                )
            return httpx.Response(200, json=examples[name])

        for name, spec in f.INTEL.items():
            with (
                self.subTest(name=name),
                httpx.Client(transport=httpx.MockTransport(fake)) as client,
                patch.object(intel.pypdf, "PdfReader") as reader,
            ):
                reader.return_value.pages[
                    0
                ].extract_text.return_value = "Reported results"
                rows = f.fetch(client, name, spec["example"], 1, "fixture:key")
                self.assertEqual(len(rows), 1)
                self.assertNotIn("fixture", str(rows))
                self.assertIsInstance(rows[0], dict)

    def test_report_inputs(self):
        for invalid in (
            {"report": "https://example.org"},
            {"page": "0"},
            {"item": "-1"},
        ):
            with self.assertRaises(ValueError):
                f.query(
                    "report_page", {**f.SOURCES["report_page"]["example"], **invalid}
                )

    def test_age(self):
        today = date(2026, 12, 21)

        def age(name, rows):
            return freshness.summarize(name, {}, rows, today)

        self.assertEqual(
            age("port_teu", [{"date": "2022-10-01"}])["status"], "older_than_threshold"
        )
        self.assertEqual(age("orders", [{"period": "Oct. 2026p"}])["age_days"], 51)
        self.assertEqual(
            age("orders", [{"period": "Oct. 2026p"}])["provider_flags"], ["preliminary"]
        )
        self.assertEqual(
            age("bls", [{"period": "M11", "year": "2026"}])["latest_period"], "2026-11"
        )
        self.assertEqual(age("alerts", [])["status"], "no_records")
        self.assertEqual(age("toyota_annual", [{}])["status"], "unknown")
        self.assertEqual(
            age("factory_output", [{"date": "2026-12-01"}])["status"],
            "period_not_closed",
        )
        self.assertEqual(
            age("hyster_earnings", [{"document": "2026-11-05-RESULTS"}])[
                "latest_publication"
            ],
            "2026-11-05",
        )
        self.assertEqual(
            age("orders", [{"period": "Feb. 2024r"}])["latest_period"], "2024-02"
        )
        self.assertEqual(
            age("financials", [{"filed": "2026-12-20", "end": "2023-01-01"}])[
                "age_basis"
            ],
            "period_end",
        )
