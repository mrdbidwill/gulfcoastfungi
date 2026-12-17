"""Compare two of the kept count files: what each place gained between them.

Usage (from the repository folder): python3 -m tools.compare_counts [states|counties] [FROM] [TO]
    FROM and TO are dates of files in data/ (2026-11-03); without them, the oldest and the newest.
"""

import sys

from tools import counts


def changes(kind, old_rows, new_rows):
    """(place, old ITS, new ITS, old observations, new observations), the largest ITS gain first."""
    old, new = counts.by_place(kind, old_rows), counts.by_place(kind, new_rows)
    rows = [
        (" ".join(k).strip(), *(int(r[k][f]) for f in ("dna_its", "fungi_verifiable") for r in (old, new)))
        for k in old.keys() & new.keys()
    ]
    return sorted(rows, key=lambda r: (r[1] - r[2], r[0]))


def main(kind="states", first=None, last=None):
    kind = {"states": counts.STATES, "counties": counts.COUNTIES}[kind]
    kept = {counts.day(p): p for p in counts.files(kind)}
    first, last = first or min(kept), last or max(kept)
    if first not in kept or last not in kept:
        sys.exit(f"dates kept: {', '.join(kept)}")
    print(f"{first} to {last}: place, with ITS barcode, fungi observations")
    for place, a, b, c, d in changes(kind, counts.read(kept[first]), counts.read(kept[last])):
        print(f"{place:32} {a:>8,} -> {b:>8,} ({b - a:+,})   {c:>11,} -> {d:>11,} ({d - c:+,})")


if __name__ == "__main__":
    main(*sys.argv[1:])
