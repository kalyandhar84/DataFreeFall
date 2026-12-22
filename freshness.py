"""Report observed data age separately from cache/transport timestamps."""

import calendar
import re
from datetime import date, datetime

GROUPS = {
    "annual": "worldbank comtrade trade eurostat unido metals logistics ports rail hightech employment",
    "monthly": "census monthly_trade trade_monthly capacity factory_output truck_ppi bls bts freight orders shipments inventories turnover production eia port_teu",
    "weekly": "diesel",
    "quarterly": "toyota_earnings kion_earnings hyster_earnings",
    "annual reports": "toyota_annual kion_annual jungheinrich_annual hyster_annual",
    "daily": "opportunities",
    "event-driven": "alerts recalls sec financials crown_news news awards",
}
CADENCE = {name: freq for freq, names in GROUPS.items() for name in names.split()}
CUTOFF = {"annual": 550, "monthly": 90, "weekly": 21}
PUBLICATION = {
    "awards": "Last Modified Date",
    "datacite": "published",
    "sec": "filingDate",
    "financials": "filed",
    "opportunities": "postedDate",
    "port_news": "seendate",
    "arxiv": "published",
    "recalls": "RecallDate",
    "alerts": "sent",
    "openalex": "publication_year",
    "uspto": "filingDate",
    "news": "seendate",
}


def parse(value):
    s = str(value).strip()
    if re.fullmatch(r"\d{8}T\d{6}Z", s):
        s = f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    if re.match(r"\d{4}-\d\d-\d\d", s):
        s = s[:10]
    for fmt in (
        "%Y-%m-%d",
        "%Y-%m",
        "%Y",
        "%b %Y",
        "%B %Y",
        "%Y %b",
        "%Y %B",
        "%m/%d/%Y",
    ):
        try:
            d = datetime.strptime(s, fmt).date()
            if fmt == "%Y":
                return d.replace(month=12, day=31), s
            if fmt not in ("%Y-%m-%d", "%m/%d/%Y"):
                return d.replace(
                    day=calendar.monthrange(d.year, d.month)[1]
                ), d.isoformat()[:7]
            return d, d.isoformat()
        except ValueError:
            continue
    return None


def summarize(source, params, rows, today=None):
    today = today or date.today()
    cadence = CADENCE.get(source, "variable")
    cutoff = CUTOFF.get(cadence)
    periods = []
    publications = []
    statuses = set()
    for r in rows:
        value = None
        if source == "bls":
            statuses.update(f["text"] for f in r.get("footnotes", []) if f.get("text"))
            period = str(r.get("period", ""))
            if re.fullmatch("M(0[1-9]|1[0-2])", period):
                value = f"{r.get('year')}-{period[1:]}"
        elif source in ("orders", "shipments", "inventories"):
            value = str(r.get("period", "")).replace(".", "").replace("Sept ", "Sep ")
            if value.endswith(("p", "r")):
                statuses.add("preliminary" if value.endswith("p") else "revised")
                value = value[:-1]
        elif source in ("financials", "sec"):
            value = r.get("end") or r.get("reportDate")
        elif source == "awards":
            value = None
        elif source == "osha":
            value = r.get("EventDate")
        elif source.startswith("fred_") or source in (
            "worldbank",
            "logistics",
            "ports",
            "rail",
            "hightech",
            "employment",
            "bts",
            "freight",
            "fred",
            "factory_output",
            "capacity",
            "truck_ppi",
            "diesel",
            "port_teu",
        ):
            value = r.get("date")
            if cadence == "monthly":
                value = str(value)[:7]
        elif source == "metals":
            value = r.get("year")
        elif source == "naics":
            value = "2022"
        elif source == "eia":
            value = r.get("period")
        else:
            value = params.get("year") or params.get("month")
        if parsed := parse(value):
            periods.append(parsed)
        pub = r.get(PUBLICATION.get(source, ""))
        if source == "crossref":
            parts = (r.get("published") or {}).get("date-parts") or [[]]
            pub = "-".join(str(v).zfill(2) for v in parts[0])
        if source == "ism":
            matched = re.search(r"/(20\d\d-\d\d)/", r.get("url", ""))
            pub = matched[1] if matched else None
        if source == "hyster_earnings":
            pub = r.get("document", "")[:10]
        if parsed := parse(pub):
            publications.append(parsed)
        if r.get("estimate") is True:
            statuses.add("estimate")
        if r.get("status") and source in ("eurostat", "turnover", "production"):
            statuses.add(str(r["status"]))
    latest = max(periods or publications, default=None)
    age = max(0, (today - latest[0]).days) if latest else None
    flag = "no_records" if not rows else "unknown"
    if latest:
        flag = (
            "dated"
            if not cutoff
            else ("older_than_threshold" if age > cutoff else "within_threshold")
        )
        if latest[0] > today and periods:
            flag = "period_not_closed"
    return dict(
        cadence=cadence,
        latest_period=max(periods)[1] if periods else None,
        latest_publication=max(publications)[1] if publications else None,
        age_basis="period_end" if periods else "publication" if publications else None,
        age_days=age,
        threshold_days=cutoff,
        status=flag,
        as_of=today.isoformat(),
        provider_flags=sorted(statuses),
    )
