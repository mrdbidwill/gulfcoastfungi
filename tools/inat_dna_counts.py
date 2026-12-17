"""Counts for the Data pages (/data/, /data/all/): fungi observations on iNaturalist, and how many carry the
observation fields DNA Barcode ITS or DNA Barcode LSU, for every US state, Canadian province and territory, the two
countries and the world. The places are those of the newest file (tools/counts.py). 268 requests at one every 3
seconds, about 14 minutes (R8 iNaturalist pace, tools/inat.py); finished places are kept (tools.inat.Progress).

Usage (from the repository folder): python3 -m tools.inat_dna_counts
    -> data/held/new/inat_dna_counts_<date the job started>.csv   (tools/monthly_refresh.py checks and publishes it)
"""

import datetime

from tools import counts
from tools.inat import Progress, count_fungi

BARCODES = {"dna_its": {"field:DNA Barcode ITS": ""}, "dna_lsu": {"field:DNA Barcode LSU": ""}}


def main(date=None):
    done = Progress(counts.STATES)
    rows = []
    for last in counts.read(counts.files(counts.STATES)[-1]):
        key = f"{last['country']}|{last['place']}"
        if key not in done:
            place_id = last["place_id"] or None
            r = {k: last[k] for k in ("place", "country", "gulf", "place_id")}
            r["fungi_verifiable"] = count_fungi(place_id)
            r["fungi_research_grade"] = count_fungi(place_id, quality_grade="research")
            for field, extra in BARCODES.items():
                r[field] = count_fungi(place_id, **extra)
            r["read_on"] = datetime.date.today().isoformat()
            done[key] = r
            print(r, flush=True)
        rows.append(done[key])
    counts.write(counts.STATES, date or done.started.isoformat(), rows)
    done.finish()


if __name__ == "__main__":
    main()
