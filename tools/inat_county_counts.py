"""Counts for /data/counties/: fungi observations on iNaturalist, and how many carry DNA Barcode ITS, for every county
(parish in Louisiana) of the five Gulf states. The counties are those of the newest file (tools/counts.py), first
matched by name to the US Census 2020 county list on 2026-11-03. 1,068 requests at one every 3 seconds (R8
iNaturalist pace, tools/inat.py): two runs, as each run stops at 1,000 requests. Finished counties are kept
(tools.inat.Progress), so run the same command again until it writes the file.

Usage (from the repository folder): python3 -m tools.inat_county_counts
    -> data/held/new/inat_county_counts_<date the job started>.csv   (tools/monthly_refresh.py checks and publishes it)
"""

import datetime

from tools import counts
from tools.inat import Progress, count_fungi


def main(date=None):
    done = Progress(counts.COUNTIES)
    rows = []
    for last in counts.read(counts.files(counts.COUNTIES)[-1]):
        key = f"{last['state']}|{last['county']}"
        if key not in done:
            r = {k: last[k] for k in ("state", "county", "place_id")}
            r["fungi_verifiable"] = count_fungi(last["place_id"])
            r["dna_its"] = count_fungi(last["place_id"], **{"field:DNA Barcode ITS": ""})
            r["read_on"] = datetime.date.today().isoformat()
            done[key] = r
            print(r, flush=True)
        rows.append(done[key])
    counts.write(counts.COUNTIES, date or done.started.isoformat(), rows)
    done.finish()


if __name__ == "__main__":
    main()
