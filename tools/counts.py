"""The dated count files behind the Data pages: data/<kind>_<date>.csv, one a month, kept for good so that progress
can be compared (docs/DECISIONS.md 2026-12-17). A file is never overwritten.

New counts are written to data/held/new/ and move to data/, where the site reads them, only after problems() finds
nothing wrong (tools/monthly_refresh.py). The places counted, with their iNaturalist place numbers, are those of the
newest file, so every file covers the same places. The column read_on is the day each place was read (a count can take
more than one day); the first files, of 2026-11-03, were read in one day and have no such column.
"""

import csv

from tools.paths import DATA, HELD

STATES, COUNTIES = "inat_dna_counts", "inat_county_counts"
KEYS = {STATES: ("country", "place"), COUNTIES: ("state", "county")}
COUNTS = {
    STATES: ("fungi_verifiable", "fungi_research_grade", "dna_its", "dna_lsu"),
    COUNTIES: ("fungi_verifiable", "dna_its"),
}
NEW = HELD / "new"


def files(kind, folder=None):
    """Every dated file of that kind, oldest first."""
    return sorted((folder or DATA).glob(f"{kind}_*.csv"))


def day(path):
    """The date in the file's name, as 2026-11-03."""
    return path.stem[-10:]


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def by_place(kind, rows):
    return {tuple(r[k] for k in KEYS[kind]): r for r in rows}


def write(kind, date, rows):
    """Save new counts in data/held/new/. Mode "x" refuses to replace a file."""
    NEW.mkdir(parents=True, exist_ok=True)
    path = NEW / f"{kind}_{date}.csv"
    with path.open("x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", path, flush=True)
    return path


def problems(kind, old_rows, new_rows):
    """Reasons not to publish new_rows: a place missing or added, or a count that moved further than a month explains
    (a place iNaturalist removed counts 0; a filter iNaturalist ignored counts far too many)."""
    old, new = by_place(kind, old_rows), by_place(kind, new_rows)
    found = [f"{' '.join(k)}: in only one of the two files" for k in sorted(old.keys() ^ new.keys())]
    for key in sorted(old.keys() & new.keys()):
        for field in COUNTS[kind]:
            a, b = int(old[key][field]), int(new[key][field])
            most = 1.5 * a + 500 if field.startswith("fungi") else 3 * a + 1000
            if b < 0.9 * a - 10 or b > most or b > int(new[key]["fungi_verifiable"]):
                found.append(f"{' '.join(key)} {field}: {a} -> {b}")
    return found
