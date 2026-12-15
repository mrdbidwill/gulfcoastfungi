"""Counts for /data/counties/: fungi observations on iNaturalist, and how many carry DNA Barcode ITS, for every county
(parish in Louisiana) of the five Gulf states. Counties come from the US Census 2020 county list
(national_county2020.txt, pipe-separated, columns STATE and COUNTYNAME), downloaded by hand from census.gov and given
as the argument. About 1,600 requests at one every 3 seconds (R8 iNaturalist pace, tools/inat.py): two runs, as
each run stops at 1,000 requests. Finished counties are kept (tools.inat.Progress), so run the same command again
until it writes the file.

Usage (from the repository folder): python3 -m tools.inat_county_counts national_county2020.txt
    -> data/inat_county_counts_<date the job started>.csv
"""

import csv
import re
import sys
import unicodedata

from tools.inat import Progress, count_fungi, get
from tools.paths import DATA

STATE_PLACES = {"AL": 19, "FL": 21, "LA": 27, "MS": 37, "TX": 18}
STATE_NAMES = {"AL": "Alabama", "FL": "Florida", "LA": "Louisiana", "MS": "Mississippi", "TX": "Texas"}
COLUMNS = ["state", "county", "place_id", "fungi_verifiable", "dna_its"]


def _norm(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z]", "", s.lower())


def find_county(name, state_place):
    """iNaturalist's county place (admin level 20) inside the state: exact name first, else the first county."""
    base = re.sub(r"\s+(County|Parish)$", "", name)
    candidates = [
        p
        for p in get("places/autocomplete", q=base, per_page=30)["results"]
        if p.get("admin_level") == 20 and state_place in (p.get("ancestor_place_ids") or [])
    ]
    exact = [p for p in candidates if _norm(p["name"]) in (_norm(base), _norm(name))]
    return (exact or candidates or [None])[0]


def main(census_file):
    done = Progress("inat_county_counts")
    if "states checked" not in done:
        for code, place_id in STATE_PLACES.items():
            name = get(f"places/{place_id}")["results"][0]["name"]
            if name != STATE_NAMES[code]:
                sys.exit(f"place {place_id} is {name}, not {STATE_NAMES[code]}: stopping")
        done["states checked"] = True
    with open(census_file, encoding="utf-8") as f:
        counties = [r for r in csv.DictReader(f, delimiter="|") if r["STATE"] in STATE_PLACES]
    rows = []
    for c in counties:
        key = f"{c['STATE']}|{c['COUNTYNAME']}"
        if key in done:
            rows.append(done[key])
            continue
        p = find_county(c["COUNTYNAME"], STATE_PLACES[c["STATE"]])
        r = {"state": c["STATE"], "county": c["COUNTYNAME"], "place_id": "", "fungi_verifiable": "", "dna_its": ""}
        if p is None:
            print("NO PLACE:", c["STATE"], c["COUNTYNAME"], file=sys.stderr, flush=True)
        else:
            r.update(
                place_id=p["id"],
                fungi_verifiable=count_fungi(p["id"]),
                dna_its=count_fungi(p["id"], **{"field:DNA Barcode ITS": ""}),
            )
        rows.append(r)
        done[key] = r
        print(r, flush=True)
    out = DATA / f"inat_county_counts_{done.started.isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    done.finish()
    print("wrote", out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
