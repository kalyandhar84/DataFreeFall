"""Run public source examples. No credentials or local files are used."""

from concurrent.futures import ThreadPoolExecutor

from datafreefall import SOURCES, ProviderError, query


def check(name):
    try:
        result = query(name, SOURCES[name]["example"], limit=1)
        if not result["records"] and name not in ("alerts",):
            raise ValueError("empty result")
        print(name, "OK", result["freshness"]["status"], result["endpoint"], flush=True)
        return True
    except (ProviderError, ValueError) as exc:
        print(name, str(exc), flush=True)
        return False


if __name__ == "__main__":
    names = [n for n, s in SOURCES.items() if not s["requires"]]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(check, names))
    print(sum(results), "of", len(names), "public checks passed")
    raise SystemExit(int(not all(results)))
