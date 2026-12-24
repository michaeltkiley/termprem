"""Write docs/summary.json, the small machine-readable record the website collects across trackers: the latest 10-year yield
and term-premium estimates from docs/termprem.csv (written by 06), and the FOMC's current target range for the federal funds
rate from FRED. Estimates nothing. Past values are kept by git history of the file.

The target range is dated as FRED dates it, by the day it is in effect: a decision announced on day t appears on day t+1.

Per measure: inputs_id changes when the reading or its date changes, so "no new data" can be told apart from an unchanged value.

Usage: python 07_write_summary.py
"""
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from lib_fetch import fetch_fred

ROOT = Path(__file__).resolve().parent.parent
YIELDS = [  # column in termprem.csv (also the measure id), label, source
    ("yield_10y", "10-year Treasury yield", "official"),
    ("tp10_discounted_var", "10-year term premium, discounted VAR", "model"),
    ("tp10_recursive_var", "10-year term premium, recursive VAR", "model"),
    ("tp10_kim_wright", "10-year term premium, Kim-Wright", "external"),
    ("tp10_acm", "10-year term premium, ACM", "external"),
]
TARGET = [("DFEDTARL", "policy_rate_lower", "Federal funds target range, lower limit"),
          ("DFEDTARU", "policy_rate_upper", "Federal funds target range, upper limit")]


def measure(id, label, value, date, source):
    inputs_id = hashlib.sha256(json.dumps([id, date, value]).encode()).hexdigest()[:16]
    return {"id": id, "label": label, "value": value, "unit": "percent", "reference_period": date, "target_period": date,
            "data_through": date, "inputs_id": inputs_id, "source": source, "provenance": "as_published"}


def latest(rows, column, date_column):
    """(date, value) of the last row with a value: the sources publish on different lags."""
    return next((r[date_column], float(r[column])) for r in reversed(rows) if r[column] not in ("", "."))


def build(yield_rows, target_rows, now):
    measures = []
    for column, label, source in YIELDS:
        date, value = latest(yield_rows, column, "date")
        measures.append(measure(column, label, value, date, source))
    for column, id, label in TARGET:
        date, value = latest(target_rows, column, "observation_date")
        measures.append(measure(id, label, value, date, "official"))
    return {"schema": 1, "tracker": "termprem", "run_time": now.isoformat(timespec="seconds"), "status": "ok",
            "code_version": None, "measures": measures}


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def main():
    target_path = ROOT / "data" / "fedtarget.csv"
    fetch_fred([s for s, _, _ in TARGET], target_path, force=True)
    out = ROOT / "docs" / "summary.json"
    summary = build(read(ROOT / "docs" / "termprem.csv"), read(target_path), datetime.now(timezone.utc))
    out.write_text(json.dumps(summary, indent=1, allow_nan=False) + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
