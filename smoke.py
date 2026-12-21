"""Run public source examples. No credentials or local files are used."""

from concurrent.futures import ThreadPoolExecutor

from datafreefall import SOURCES, query


def check(name):
    try:
        result = query(name, SOURCES[name]["example"], limit=1)
        if not result["records"]:
            raise ValueError("empty result")
        print(name, "OK", flush=True)
        return True
    except Exception as exc:
        print(name, str(exc), flush=True)
        return False


if __name__ == "__main__":
    names = [n for n, s in SOURCES.items() if not s["requires"]]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(check, names))
    print(sum(results), "of", len(names), "queries returned records")
    raise SystemExit(int(not all(results)))
