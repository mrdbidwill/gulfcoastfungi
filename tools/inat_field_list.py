"""The observation-field list for /data/inat-help/. Searches iNaturalist's observation fields for fungus-related
words, keeps fields used at least MIN_VALUES times, and counts how many Fungi observations (all quality grades,
worldwide) carry each one with at least COUNT_MIN values. One request every 3 seconds, at most 1,000 a run (R8
iNaturalist pace, tools/inat.py); if a run stops at the cap, run it again: finished work is kept (tools.inat.Progress).

Writes two files:
  data/inat_fields_<date>.json                  names, kinds and counts (facts; public, CC0)
  data/held/inat_field_descriptions_<date>.json  each field's description as its creator wrote it on iNaturalist
                                                 (kept off GitHub until Will decides; DATA_LICENSE.md)

Usage (from the repository folder): python3 -m tools.inat_field_list
"""

import json
import os

from tools.inat import FUNGI, Progress, get
from tools.paths import DATA, HELD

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


def main():
    done = Progress("inat_field_list")
    if "search" not in done:
        done["search"] = search_fields()
    found = {int(k): v for k, v in done["search"].items()}
    fields, descriptions = [], {}
    for fid, f in sorted(found.items(), key=lambda kv: -kv[1]["values_count"]):
        if f["values_count"] < COUNT_MIN:
            continue
        key = f"count {fid}"
        if key not in done:
            done[key] = get("observations", taxon_id=FUNGI, per_page=0, **{"field:" + f["name"]: ""})["total_results"]
        n = done[key]
        fields.append({"id": fid, "name": f["name"], "datatype": f["datatype"], "fungi_count": n})
        descriptions[str(fid)] = f.get("description") or ""
    day = done.started.isoformat()
    public = {"read_on": day, "min_values": COUNT_MIN, "keywords": KEYWORDS, "fields": fields}
    (DATA / f"inat_fields_{day}.json").write_text(json.dumps(public, indent=1, ensure_ascii=False), encoding="utf-8")
    HELD.mkdir(exist_ok=True)
    (HELD / f"inat_field_descriptions_{day}.json").write_text(
        json.dumps(descriptions, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    done.finish()
    print("wrote", len(fields), "fields for", day)


if __name__ == "__main__":
    main()
