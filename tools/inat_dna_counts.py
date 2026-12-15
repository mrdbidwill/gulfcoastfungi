"""Counts for the Data pages (/data/, /data/all/): fungi observations on iNaturalist, and how many carry the
observation fields DNA Barcode ITS or DNA Barcode LSU, for every US state, Canadian province and territory, the two
countries and the world. About 340 requests at one every 3 seconds, about 17 minutes (R8 iNaturalist pace, tools/inat.py).

Usage (from the repository folder): python3 -m tools.inat_dna_counts   -> data/inat_dna_counts_<date>.csv
"""

import csv
import datetime
import sys
import unicodedata

from tools.inat import count_fungi, get
from tools.paths import DATA

US_STATES = [
    "Alabama",
    "Alaska",
    "Arizona",
    "Arkansas",
    "California",
    "Colorado",
    "Connecticut",
    "Delaware",
    "Florida",
    "Georgia",
    "Hawaii",
    "Idaho",
    "Illinois",
    "Indiana",
    "Iowa",
    "Kansas",
    "Kentucky",
    "Louisiana",
    "Maine",
    "Maryland",
    "Massachusetts",
    "Michigan",
    "Minnesota",
    "Mississippi",
    "Missouri",
    "Montana",
    "Nebraska",
    "Nevada",
    "New Hampshire",
    "New Jersey",
    "New Mexico",
    "New York",
    "North Carolina",
    "North Dakota",
    "Ohio",
    "Oklahoma",
    "Oregon",
    "Pennsylvania",
    "Rhode Island",
    "South Carolina",
    "South Dakota",
    "Tennessee",
    "Texas",
    "Utah",
    "Vermont",
    "Virginia",
    "Washington",
    "West Virginia",
    "Wisconsin",
    "Wyoming",
    "District of Columbia",
]
CA_PROVINCES = [
    "Alberta",
    "British Columbia",
    "Manitoba",
    "New Brunswick",
    "Newfoundland and Labrador",
    "Nova Scotia",
    "Ontario",
    "Prince Edward Island",
    "Quebec",
    "Saskatchewan",
    "Northwest Territories",
    "Nunavut",
    "Yukon",
]
GULF = {"Texas", "Louisiana", "Mississippi", "Alabama", "Florida"}
COUNTRY_PLACE = {"US": 1, "CA": 6712}
BARCODES = {"dna_its": {"field:DNA Barcode ITS": ""}, "dna_lsu": {"field:DNA Barcode LSU": ""}}
COLUMNS = ["place", "country", "gulf", "place_id", "fungi_verifiable", "fungi_research_grade", "dna_its", "dna_lsu"]


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def find_state(name, country):
    """iNaturalist's state or province place (admin level 10) of that name inside the country."""
    for p in get("places/autocomplete", q=name, per_page=20)["results"]:
        in_country = COUNTRY_PLACE[country] in (p.get("ancestor_place_ids") or [])
        if p.get("admin_level") == 10 and in_country and _norm(p["name"]) == _norm(name):
            return p
    return None


def row(place, country, place_id):
    r = {"place": place, "country": country, "gulf": place in GULF, "place_id": place_id or ""}
    r["fungi_verifiable"] = count_fungi(place_id)
    r["fungi_research_grade"] = count_fungi(place_id, quality_grade="research")
    for key, extra in BARCODES.items():
        r[key] = count_fungi(place_id, **extra)
    return r


def main():
    rows = []
    for name, country in [(n, "US") for n in US_STATES] + [(n, "CA") for n in CA_PROVINCES]:
        p = find_state(name, country)
        if p is None:
            sys.exit(f"no iNaturalist place found for {name}: stopping so the table is never incomplete")
        rows.append(row(name, country, p["id"]))
        print(rows[-1], flush=True)
    for name, place_id in (("United States", 1), ("Canada", 6712), ("World", None)):
        rows.append(row(name, "", place_id))
        print(rows[-1], flush=True)
    out = DATA / f"inat_dna_counts_{datetime.date.today().isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print("wrote", out)


if __name__ == "__main__":
    main()
