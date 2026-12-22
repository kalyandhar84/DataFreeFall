"""Industrial datasets with fixed upstream routes."""

import csv
import html
import io
import re
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

import openpyxl
import pypdf
from defusedxml import ElementTree

PATTERNS = dict(
    partner="[0-9]{1,3}",
    flow="[XM]",
    naics="[0-9]{6}",
    material="copper|lithium|steel",
    publication="[A-Z]{2}[0-9]{5,12}[A-Z][0-9]?",
    term="[A-Za-z0-9][A-Za-z0-9 -]{0,79}",
    industry="[A-Za-z][A-Za-z -]{1,65}",
    concept="Assets|Liabilities|NetIncomeLoss|Revenues",
)
WB = {
    "logistics": ("LP.LPI.OVRL.XQ", "Logistics performance score"),
    "ports": ("IS.SHP.GOOD.TU", "Container port traffic (TEU)"),
    "rail": ("IS.RRS.GOOD.MT.K6", "Rail freight (million ton-km)"),
    "hightech": ("TX.VAL.TECH.CD", "High technology exports (current USD)"),
    "employment": ("SL.IND.EMPL.ZS", "Industry share of employment (%)"),
}
M3 = {"shipments": 1, "orders": 2, "inventories": 4}
EU = {"turnover": "sts_intv_m", "production": "sts_inpr_m"}

TOYOTA = "https://www.toyota-industries.com/company/financial/"
KION = "https://www.kiongroup.com/en/Investors/Events-Publications/Publications/"
DISCLOSURES = {
    "hyster_earnings": (
        "Hyster-Yale",
        "earnings releases",
        "https://ir.hyster-yale.com/news-releases",
        r".*ANNOUNCES-.*-RESULTS",
    ),
    "hyster_annual": (
        "Hyster-Yale",
        "annual reports",
        "https://ir.hyster-yale.com/annual-report",
        r"HY-.*-Annual-Report\.pdf",
    ),
    "ita": (
        "Industrial Truck Association",
        "public newsroom documents",
        "https://www.indtrk.org/newsroom",
        r".*\.pdf",
    ),
    "toyota_annual": (
        "Toyota Industries",
        "annual financial reports",
        TOYOTA + "reports/index.html",
        r"\d{4}_annual_financial_report_E\.pdf",
    ),
    "toyota_earnings": (
        "Toyota Industries",
        "earnings releases",
        TOYOTA + "results/index.html",
        r"\d{4}_[1-4]Q_summary_E\.pdf",
    ),
    "kion_annual": (
        "KION Group",
        "annual reports",
        KION,
        r".*annual[-_ ]report.*\.pdf",
    ),
    "kion_earnings": (
        "KION Group",
        "results press releases",
        KION,
        r".*press[-_ ]release.*\.pdf",
    ),
    "jungheinrich_annual": (
        "Jungheinrich",
        "annual reports",
        "https://www.jungheinrich.com/en/investor-relations/reports-publications-6224",
        r".*(?:gb20\d\d|geschaeftsbericht|annual-report).*\.pdf",
    ),
    "crown_news": (
        "Crown Equipment",
        "corporate news",
        "https://www.crown.com/en-us/sitemap.xml",
        r"[\w-]+\.html",
    ),
}


class ReportLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.links.append(href)


def disclosures(name, text):
    company, kind, base, pattern = DISCLOSURES[name]
    host = urlsplit(base).netloc
    if name == "jungheinrich_annual":
        host = "media-live2.prod.scw.jungheinrichcloud.com"
    if name == "crown_news":
        try:
            root = ElementTree.fromstring(text)
        except ElementTree.ParseError as exc:
            raise ValueError("Invalid sitemap") from exc
        links = [e.text for e in root.iterfind(".//{*}loc") if e.text]
    else:
        parser = ReportLinks()
        parser.feed(text)
        links = parser.links
    rows = {}
    for link in links:
        url = urljoin(base, link).split("#")[0]
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != host:
            continue
        if name == "crown_news" and not parts.path.startswith(
            "/en-us/newsroom/articles/corporate-news/"
        ):
            continue
        filename = unquote(parts.path.rsplit("/", 1)[-1])
        if re.fullmatch(pattern, filename, re.IGNORECASE):
            rows[url] = dict(company=company, category=kind, document=filename, url=url)
    if not rows:
        raise ValueError("No matching official links")
    return list(rows.values())


def catalog(source):
    d = {
        "trade": source(
            "Bilateral equipment trade, value and reported quantities, X export or M import",
            "https://comtradeapi.un.org/public/v1/preview/C/A/HS",
            dict(reporter="842", partner="124", hs="842710", year="2023", flow="X"),
        ),
        "naics": source(
            "US 2022 NAICS industry definition",
            "https://www.census.gov/naics/2022NAICS/2022_NAICS_Descriptions.xlsx",
            dict(naics="333924"),
        ),
        "metals": source(
            "USGS 2026 annual prices or steel mill PPI, 2021-25",
            "https://pubs.usgs.gov/periodicals/mcs2026",
            dict(material="lithium"),
        ),
        "patent": source(
            "Google Patents publication lookup",
            "https://patents.google.com/patent",
            dict(publication="US12675115B2"),
        ),
        "openalex": source(
            "Research works",
            "https://api.openalex.org/works",
            dict(term="warehouse automation"),
        ),
        "crossref": source(
            "Research title search",
            "https://api.crossref.org/works",
            dict(term="forklift safety"),
        ),
        "datacite": source(
            "Research datasets", "https://api.datacite.org/dois", dict(term="robotics")
        ),
        "freight": source(
            "BTS monthly US freight transportation services index",
            "https://data.bts.gov/resource/crem-w557.json",
            {},
        ),
        "awards": source(
            "US federal procurement contracts",
            "https://api.usaspending.gov/api/v2/search/spending_by_award/",
            dict(term="forklift"),
        ),
        "financials": source(
            "SEC company US GAAP facts in USD",
            "https://data.sec.gov/api/xbrl/companyconcept",
            dict(cik="0000037996", concept="Assets"),
            "SEC_USER_AGENT",
        ),
        "osha": source(
            "Federal severe injury CSV, narrative keyword filter",
            "https://www.osha.gov/severe-injury-reports",
            dict(term="forklift"),
            "OSHA_CSV",
        ),
    }
    for k, n in M3.items():
        d[k] = source(
            "Census M3 " + k + " (seasonally adjusted USD millions)",
            f"https://www.census.gov/manufacturing/m3/prel/table{n}p.xlsx",
            dict(industry="All manufacturing"),
        )
    for k, (code, label) in WB.items():
        d[k] = source(
            label + ", latest nonempty annual observations",
            "https://api.worldbank.org/v2/country",
            dict(country="USA"),
        )
    for k, code in EU.items():
        d[k] = source(
            "Manufacturing " + k + " (2021=100, unadjusted)",
            "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
            + code,
            dict(geo="DE", month="2024-01"),
        )
    for name, (company, kind, url, _) in DISCLOSURES.items():
        d[name] = source(
            f"{company} official {kind}, links only in publisher order", url, {}
        )
    return d


def spreadsheet(content, name, p):
    book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    rows = list(book.active.values)
    book.close()
    if name == "naics":
        return [
            dict(code=str(r[0]), title=r[1], description=r[2])
            for r in rows
            if str(r[0]) == p["naics"]
        ]
    if rows[4][2] != "Seasonally Adjusted" or not str(rows[1][0]).startswith(
        f"Table {M3[name]}."
    ):
        raise ValueError
    return [
        dict(
            industry=re.split(r"[.�…]", str(r[0]))[0].strip().rstrip("0123456789"),
            period=f"{rows[7][i]} {rows[8][i]}",
            value=r[i],
        )
        for r in rows[11:]
        if p["industry"].lower() in str(r[0]).lower()
        for i in (2, 3, 4)
        if isinstance(r[i], (int, float))
    ]


METALS = {
    "steel": (
        "iron-steel",
        "Producer price index, steel mill products",
        "PPI 1982=100",
    ),
    "copper": ("copper", "U.S. producer, cathode", "US cents/lb"),
    "lithium": (
        "lithium",
        "dollars per metric ton",
        "USD/metric ton battery-grade lithium carbonate",
    ),
}


def metal_rows(text, material):
    _, prefix, unit = METALS[material]
    line = next((s for s in text.splitlines() if s.strip().startswith(prefix)), "")
    values = line.split()[-5:]
    if len(values) != 5:
        raise ValueError
    return [
        dict(year=2021 + i, value=float(v.replace(",", "")), unit=unit, estimate=i == 4)
        for i, v in enumerate(values)
    ][::-1]


def fetch(client, name, p, limit, key, url):
    if name in DISCLOSURES:
        return disclosures(name, client.get(url).raise_for_status().text)

    def get(**kw):
        return client.get(url, params=kw).raise_for_status().json()

    if name in WB:
        code = WB[name][0]
        url += f"/{p['country']}/indicator/{code}"
        return get(format="json", mrnev=limit)[1] or []
    if name in EU:
        data = get(
            geo=p["geo"],
            time=p["month"],
            nace_r2="C",
            unit="I21",
            s_adj="NSA",
            **({"indic_bt": "PRD"} if name == "production" else {}),
        )
        if any(n > 1 for n in data["size"]):
            raise ValueError
        return [
            dict(value=v, status=data.get("status", {}).get(i))
            for i, v in data["value"].items()
        ]
    if name in M3 or name == "naics":
        return spreadsheet(client.get(url).raise_for_status().content, name, p)
    if name == "metals":
        m = p["material"]
        pdf = client.get(url + "/mcs2026-" + METALS[m][0] + ".pdf").raise_for_status()
        return metal_rows(
            pypdf.PdfReader(io.BytesIO(pdf.content)).pages[0].extract_text(), m
        )
    if name == "trade":
        return get(
            period=p["year"],
            reporterCode=p["reporter"],
            partnerCode=p["partner"],
            flowCode=p["flow"],
            cmdCode=p["hs"],
            partner2Code=0,
            customsCode="C00",
            motCode=0,
        )["data"]
    if name == "freight":
        col = "transportation_services_index_freight"
        return get(
            **{
                "$select": "date," + col,
                "$where": col + " IS NOT NULL",
                "$order": "date DESC",
                "$limit": limit,
            }
        )
    if name == "patent":
        url += "/" + p["publication"] + "/en"
        res = client.get(url).raise_for_status()
        title = re.search(r"<title>(.*?)</title>", res.text, re.DOTALL)
        if not title:
            raise ValueError
        return [dict(title=html.unescape(title[1]).strip(), url=url)]
    if name == "financials":
        url += "/CIK" + p["cik"].zfill(10) + "/us-gaap/" + p["concept"] + ".json"
        facts = client.get(url, headers={"User-Agent": key}).raise_for_status().json()
        return sorted(facts["units"]["USD"], key=lambda r: r["filed"], reverse=True)
    term = p["term"]
    if name == "osha":
        results = []
        with open(key, encoding="utf-8-sig", errors="replace", newline="") as file:
            for row in csv.DictReader(file):
                if "Final Narrative" not in row:
                    raise ValueError
                if term.casefold() in row["Final Narrative"].casefold():
                    results.append(
                        {
                            k: row.get(k)
                            for k in (
                                "EventDate",
                                "State",
                                "Primary NAICS",
                                "Final Narrative",
                            )
                        }
                    )
                    if len(results) >= limit:
                        break
        return results
    if name == "awards":
        body = dict(
            filters=dict(keywords=[term], award_type_codes=list("ABCD")),
            sort="Last Modified Date",
            order="desc",
            fields=[
                "Award ID",
                "Recipient Name",
                "Award Amount",
                "Description",
                "Last Modified Date",
                "Start Date",
                "End Date",
                "Awarding Agency",
            ],
            limit=limit,
        )
        return client.post(url, json=body).raise_for_status().json()["results"]
    if name == "openalex":
        return get(search=term, per_page=limit, select="id,title,doi,publication_year")[
            "results"
        ]
    if name == "crossref":
        return get(
            **{"query.title": term, "rows": limit, "select": "title,DOI,URL,published"}
        )["message"]["items"]
    if name == "datacite":
        rows = get(query=term, **{"page[size]": limit, "resource-type-id": "dataset"})[
            "data"
        ]
        return [
            dict(
                doi=x["id"],
                published=x["attributes"].get("published"),
                titles=x["attributes"]["titles"],
                url=x["attributes"]["url"],
            )
            for x in rows
        ]
    raise ValueError
