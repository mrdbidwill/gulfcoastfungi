"""The numbers on the Data pages, read from the CSV files in data/ (written by tools/inat_dna_counts.py and
tools/inat_county_counts.py). The newest dated file of each kind is used.
"""

import csv
import functools
import json
from pathlib import Path

from django.conf import settings

DATA_DIR = settings.BASE_DIR / "data"
HELD_DIR = DATA_DIR / "held"
GULF_ABBR = {"Alabama": "AL", "Florida": "FL", "Louisiana": "LA", "Mississippi": "MS", "Texas": "TX"}
GULF_STATES = [("AL", "Alabama"), ("FL", "Florida"), ("LA", "Louisiana"), ("MS", "Mississippi"), ("TX", "Texas")]


def newest(pattern):
    """The newest dated file matching pattern, and its date (the part of the name after the prefix)."""
    files = sorted(DATA_DIR.glob(pattern))
    if not files:
        raise FileNotFoundError(f"no file data/{pattern}")
    path = files[-1]
    prefix = pattern.split("*", 1)[0]
    return path, path.stem[len(prefix) :]


def per1000(its, obs):
    return 1000 * its / obs if obs else 0


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "–"


def _read_dates(rows, file_date):
    """The first and last day the rows were read: their read_on column, or the file's date in files without one."""
    days = [r.get("read_on") or file_date for r in rows]
    return {"first_read": min(days), "date": max(days)}


def _and(names):
    """California, Indiana, and Michigan"""
    *rest, last = list(names) or [""]
    return f"{', '.join(rest)}{',' if len(rest) > 1 else ''} and {last}" if rest else last


def _rates(r):
    """Rates formatted exactly as the old builder printed them."""
    r["per1000"] = per1000(r["dna_its"], r["fungi_verifiable"])
    r["rate1"] = f"{r['per1000']:.1f}"
    r["rate0"] = f"{r['per1000']:.0f}"


def _gulf_its(path):
    """ITS counts of the Gulf states and the United States in one dated file, with the Gulf total."""
    with path.open(encoding="utf-8") as f:
        its = {r["place"]: int(r["dna_its"]) for r in csv.DictReader(f) if r["gulf"] == "True" or r["place_id"] == "1"}
    return its | {"Gulf states together": sum(its[name] for name in GULF_ABBR)}


@functools.cache
def progress():
    """The Gulf states' ITS counts in the first file kept (the baseline) and in the newest."""
    paths = sorted(DATA_DIR.glob("inat_dna_counts_*.csv"))
    first, last = _gulf_its(paths[0]), _gulf_its(paths[-1])
    order = [*sorted(GULF_ABBR, key=lambda name: -last[name]), "Gulf states together", "United States"]
    return {
        "baseline": paths[0].stem[-10:],
        "rows": [{"place": n, "then": first[n], "now": last[n], "change": last[n] - first[n]} for n in order],
    }


@functools.cache
def state_counts():
    path, date = newest("inat_dna_counts_*.csv")
    rows = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for k in ("fungi_verifiable", "fungi_research_grade", "dna_its", "dna_lsu"):
                r[k] = int(r[k])
            _rates(r)
            r["gulf"] = r["gulf"] == "True"
            rows.append(r)
    us = [r for r in rows if r["country"] == "US"]
    ca = [r for r in rows if r["country"] == "CA"]
    nations = {r["place"]: r for r in rows if r["country"] == ""}
    by_its = sorted(us, key=lambda r: -r["dna_its"])
    us_rank = {r["place"]: i + 1 for i, r in enumerate(by_its)}
    for r in us:
        r["rank"] = us_rank[r["place"]]
        r["state_code"] = GULF_ABBR.get(r["place"], "")
    gulf = sorted((r for r in us if r["gulf"]), key=lambda r: -r["dna_its"])
    usa = nations["United States"]
    gulf_obs = sum(r["fungi_verifiable"] for r in gulf)
    gulf_its = sum(r["dna_its"] for r in gulf)
    bc = next(r for r in ca if r["place"] == "British Columbia")
    return {
        **_read_dates(rows, date),
        "us": by_its,
        "us_count": len(us),
        "ca": sorted(ca, key=lambda r: -r["dna_its"]),
        "gulf": gulf,
        "gulf_obs": gulf_obs,
        "gulf_its": gulf_its,
        "gulf_obs_pct": pct(gulf_obs, usa["fungi_verifiable"]),
        "gulf_its_pct": pct(gulf_its, usa["dna_its"]),
        "usa": usa,
        "can": nations["Canada"],
        "world": nations["World"],
        "bc": bc,
        "ahead_of_bc": _and(r["place"] for r in by_its if r["dna_its"] > bc["dna_its"]),
        "most_observed": max(gulf, key=lambda r: r["fungi_verifiable"]),
        "leaders": by_its[:5],
        "by_rate": sorted(us, key=lambda r: -r["per1000"])[:5],
    }


@functools.cache
def county_counts():
    path, date = newest("inat_county_counts_*.csv")
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["fungi_verifiable"] = int(r["fungi_verifiable"] or 0)
        r["dna_its"] = int(r["dna_its"] or 0)
        _rates(r)
    states = []
    for code, name in GULF_STATES:
        rs = sorted((r for r in rows if r["state"] == code), key=lambda r: (-r["dna_its"], -r["fungi_verifiable"]))
        states.append(
            {
                "code": code,
                "name": name,
                "unit": "Parish" if code == "LA" else "County",
                "units": "parishes" if code == "LA" else "counties",
                "rows": rs,
                "obs": sum(r["fungi_verifiable"] for r in rs),
                "its": sum(r["dna_its"] for r in rs),
                "with_any": sum(1 for r in rs if r["dna_its"] > 0),
            }
        )
    return {**_read_dates(rows, date), "states": states}


@functools.cache
def tammy():
    """The figures on the home page card "Tammy got here first" (tools/inat_observer_counts.py)."""
    path, date = newest("inat_tammy319_*.csv")
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    values = {r["measure"]: int(r["value"]) for r in rows}
    return values | _read_dates(rows, date) | {"about": round(values["fungi_verifiable"], -1)}


@functools.cache
def groups():
    with (DATA_DIR / "groups.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {
        "shown": [r for r in rows if r["status"].startswith("active")],
        "held": ", ".join(r["name"] for r in rows if r["status"].startswith("unverified")),
        "checked": max(r["checked"] for r in rows),
    }


@functools.cache
def field_list():
    """Observation fields for the iNaturalist Help page. Descriptions written by each field's creator on iNaturalist
    are kept out of the public repository (data/held/, DATA_LICENSE.md) and shown only where that file is present."""
    path, date = newest("inat_fields_*.json")
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    held: Path = HELD_DIR / f"inat_field_descriptions_{date}.json"
    descriptions = json.loads(held.read_text(encoding="utf-8")) if held.is_file() else {}
    for fld in data["fields"]:
        fld["description"] = descriptions.get(str(fld["id"]), "")
    return data | _read_dates(data["fields"], date)
