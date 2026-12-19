"""Shared idempotent-download helper for the fetch_*.py scripts."""
import os
from pathlib import Path

import requests


def fetch_if_missing(url: str, out_path: Path, force: bool = False) -> bool:
    """Download url to out_path unless it already exists. Returns True if a
    download happened, False if skipped."""
    if out_path.exists() and not force:
        print(f"{out_path} already exists, skipping (use --force to refetch)")
        return False
    out_path.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    out_path.write_bytes(resp.content)
    print(f"Fetched {url} -> {out_path} ({len(resp.content)} bytes)")
    return True


FRED_API = "https://api.stlouisfed.org/fred/series/observations"
FRED_GRAPH = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def fetch_fred(series, out_path: Path, force: bool = False) -> bool:
    """Download FRED series into one CSV (observation_date, then one column per series, blank = missing), the same layout as
    fredgraph.csv. With FRED_API_KEY set the keyed API is used, because the no-key fredgraph.csv endpoint answers HTTP 403 to
    GitHub's runners (Dec 2026); without a key, or if the API fails, fredgraph.csv is tried. Messages never contain the API URL,
    which holds the key. Returns True if a download happened, False if skipped."""
    if out_path.exists() and not force:
        print(f"{out_path} already exists, skipping (use --force to refetch)")
        return False
    key = os.environ.get("FRED_API_KEY", "").strip()
    if key:
        try:
            cols = {}
            for sid in series:
                r = requests.get(FRED_API, params=dict(series_id=sid, api_key=key, file_type="json"), timeout=60)
                r.raise_for_status()
                cols[sid] = {o["date"]: ("" if o["value"] == "." else o["value"]) for o in r.json()["observations"]}
            dates = sorted(set().union(*cols.values()))
            lines = ["observation_date," + ",".join(series)]
            lines += [d + "," + ",".join(cols[sid].get(d, "") for sid in series) for d in dates]
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text("\n".join(lines) + "\n")
            print(f"Fetched {','.join(series)} from the FRED API -> {out_path} ({len(dates)} dates)")
            return True
        except Exception as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            print(f"FRED API failed ({code or type(e).__name__}); trying fredgraph.csv")
    else:
        print("FRED_API_KEY is not set; trying fredgraph.csv (refused by FRED for GitHub's runners since Dec 2026)")
    return fetch_if_missing(FRED_GRAPH + ",".join(series), out_path, force=True)
