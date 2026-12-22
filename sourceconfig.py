"""Startup-only catalog settings. Never inject arbitrary file keys into os.environ."""

import os
import re
from pathlib import Path

from dotenv.parser import parse_stream


def read_settings():
    explicit = os.environ.get("DFF_CONFIG")
    path = Path(explicit or "sourceconfig.env")
    if explicit is None and not path.exists():
        return {}
    settings = {}
    with path.open(encoding="utf-8-sig") as stream:
        for entry in parse_stream(stream):
            if entry.error or (
                entry.key and (entry.value is None or entry.key in settings)
            ):
                raise ValueError(
                    f"Invalid or duplicate setting at line {entry.original.line}"
                )
            if entry.key:
                settings[entry.key] = entry.value
    return settings


def setting(settings, name, default=""):
    return os.environ.get(name, settings.get(name, default)).strip()


def configure(catalog, settings, source, fred_url, pdfs):
    allowed = {"DFF_ENABLED", "DFF_DISABLED", "DFF_FRED_SERIES"}
    allowed.update(s["requires"] for s in catalog.values() if s["requires"])
    if settings.keys() - allowed:
        raise ValueError(
            "Unknown setting in sourceconfig.env. Check the example template."
        )

    def items(key, default=""):
        return [
            v.strip() for v in setting(settings, key, default).split(",") if v.strip()
        ]

    result = catalog.copy()
    custom = {}
    for code in items("DFF_FRED_SERIES"):
        name = "fred_" + code.lower()
        if not re.fullmatch(r"[A-Za-z0-9_]{1,60}", code) or name in result:
            raise ValueError("Invalid or duplicate FRED series")
        custom[name] = code
        result[name] = source(f"FRED series {code}", fred_url + "?id=" + code, {})

    enabled = set(items("DFF_ENABLED", "*"))
    disabled = set(items("DFF_DISABLED"))
    if enabled == {"*"}:
        enabled = set(result)
    if (enabled | disabled) - result.keys():
        raise ValueError("Unknown connector in DFF_ENABLED or DFF_DISABLED")
    active = {k: v for k, v in result.items() if k in enabled - disabled}
    reports = [k for k in pdfs if k in active]
    if not reports:
        active.pop("report_page", None)
    elif "report_page" in active:
        spec = active["report_page"]
        active["report_page"] = dict(
            spec,
            example=dict(spec["example"], report=reports[0]),
            endpoint=active[reports[0]]["endpoint"],
        )
    return active, custom, reports
