"""The observation-field list for /data/inat-help/. Searches iNaturalist's observation fields for fungus-related
words, keeps fields used at least MIN_VALUES times, and counts how many Fungi observations (all quality grades,
worldwide) carry each one with at least COUNT_MIN values. One request every 3 seconds, at most 1,000 a run (R8
iNaturalist pace, tools/inat.py); if a run stops at the cap, run it again: finished work is kept (tools.inat.Progress).

Writes two files to data/held/new/, which tools/monthly_refresh.py checks and moves:
  inat_fields_<date>.json              to data/: names, kinds and counts (facts; public, CC0)
  inat_field_descriptions_<date>.json  to data/held/: each field's description as its creator wrote it on iNaturalist
                                       (kept off GitHub until Will decides; DATA_LICENSE.md)

Usage (from the repository folder): python3 -m tools.inat_field_list
"""

import datetime
import json
import os

from tools import counts
from tools.inat import FUNGI, Progress, get

KEYWORDS = [
    "DNA",
    "Barcode",
    "Provisional",
    "Voucher",
    "Fungarium",
    "Herbarium",
    "Accession",
    "GenBank",
    "Mushroom Observer",
    "MycoMap",
    "Mycoflora",
    "FunDiS",
    "Microscop",
    "Spore",
    "Substrate",
    "Host",
    "Habitat",
    "Sequence",
    "Collector",
    "Collection",
    "Specimen",
    "Odor",
    "KOH",
    "Chemical",
    "Associated",
    "Mycorrhiz",
    "Fluoresc",
    "Sanger",
    "Nanopore",
    "ITS",
    "LSU",
    "TEF",
    "RPB",
    "BOLD",
    "UNITE",
    "Fungal",
    "Fungus",
    "Mushroom",
    "Myco",
    "Interaction",
    "Growing on",
    "Tree",
    "Wood",
    "Cap",
    "Gill",
    "Stipe",
    "Pores",
    "Bruising",
    "Spore print",
    "Field slip",
    "Field number",
    "Catalog",
    "Duplicate",
    "Slime",
    "Lichen",
    "Number",
    "Notes",
]
MIN_VALUES = 300
COUNT_MIN = int(os.environ.get("COUNT_MIN", "1000"))
PAGES_PER_WORD = 3


def search_fields():
    found = {}
    for word in KEYWORDS:
        for page in range(1, PAGES_PER_WORD + 1):
            d = get("observation_fields/autocomplete", q=word, per_page=200, page=page)
            for f in d["results"]:
                if (f.get("values_count") or 0) >= MIN_VALUES:
                    found[f["id"]] = f
            if page * 200 >= d["total_results"]:
                break
    return found


def main(date=None):
    done = Progress(counts.FIELDS)
    if "search" not in done:
        done["search"] = search_fields()
    found = {int(k): v for k, v in done["search"].items()}
    fields, descriptions = [], {}
    for fid, f in sorted(found.items(), key=lambda kv: -kv[1]["values_count"]):
        if f["values_count"] < COUNT_MIN:
            continue
        key = f"count {fid}"
        if key not in done:
            n = get("observations", taxon_id=FUNGI, per_page=0, **{"field:" + f["name"]: ""})["total_results"]
            done[key] = {"fungi_count": n, "read_on": datetime.date.today().isoformat()}
        fields.append({"id": fid, "name": f["name"], "datatype": f["datatype"], **done[key]})
        descriptions[str(fid)] = f.get("description") or ""
    date = date or done.started.isoformat()
    counts.NEW.mkdir(parents=True, exist_ok=True)
    public = {"min_values": COUNT_MIN, "keywords": KEYWORDS, "fields": fields}
    # The public file last: it is the one whose presence says the list is complete.
    for name, content in (
        (f"inat_field_descriptions_{date}.json", descriptions),
        (counts.file_name(counts.FIELDS, date), public),
    ):
        (counts.NEW / name).write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding="utf-8")
    done.finish()
    print("wrote", len(fields), "fields for", date)


if __name__ == "__main__":
    main()
