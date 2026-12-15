"""How well agreed are the iNaturalist fungi observations that carry an ITS barcode? Pulls every verifiable fungi
observation with the DNA Barcode ITS field in the given places (200 per request, one request every 3 seconds
and at most 1,000 a run, tools/inat.py) and writes a per-observation summary. For the "Compare with sequenced finds" proposal
(PLAN.md Incoming 2026-11-08). The output names iNaturalist users, so it is written to data/held/ and never committed.

Usage (from the repository folder): python3 -m tools.inat_dna_quality PLACE_ID [PLACE_ID ...]
    -> data/held/inat_dna_quality_<date>_<places>.json
"""

import datetime
import json
import sys

from tools.inat import get
from tools.paths import HELD


def summary(o, place_id):
    t = o.get("taxon") or {}
    ofv = {f.get("name"): (f.get("value") or "") for f in o.get("ofvs") or []}
    return {
        "id": o["id"],
        "place_id": place_id,
        "observed_on": o.get("observed_on"),
        "quality": o.get("quality_grade"),
        "taxon": t.get("name"),
        "rank": t.get("rank"),
        "rank_level": t.get("rank_level"),
        "taxon_id": t.get("id"),
        "community_taxon_id": o.get("community_taxon_id"),
        "agree": o.get("num_identification_agreements"),
        "disagree": o.get("num_identification_disagreements"),
        "n_ids": len([i for i in o.get("identifications") or [] if i.get("current")]),
        "fields": sorted(k for k in ofv if k),
        "its_len": len("".join(c for c in ofv.get("DNA Barcode ITS", "") if c.isalpha())),
        "provisional": ofv.get("Provisional Species Name", ""),
        "ofv": {k: v[:200] for k, v in ofv.items() if k and not k.startswith("DNA Barcode")},
        "annotations": [a.get("controlled_attribute_id") for a in o.get("annotations") or []],
        "photo_licenses": [p.get("license_code") for p in o.get("photos") or []],
        "user": (o.get("user") or {}).get("login"),
    }


def pull(place_id):
    out, id_above = [], 0
    while True:
        res = get(
            "observations",
            place_id=place_id,
            iconic_taxa="Fungi",
            verifiable="true",
            per_page=200,
            order_by="id",
            order="asc",
            id_above=id_above,
            **{"field:DNA Barcode ITS": ""},
        )["results"]
        if not res:
            return out
        out += [summary(o, place_id) for o in res]
        id_above = res[-1]["id"]
        print(place_id, len(out), file=sys.stderr, flush=True)


def main(places):
    rows = [r for p in places for r in pull(int(p))]
    HELD.mkdir(exist_ok=True)
    out = HELD / f"inat_dna_quality_{datetime.date.today().isoformat()}_{'_'.join(places)}.json"
    stamp = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    out.write_text(json.dumps({"pulled": stamp, "rows": rows}, indent=0), encoding="utf-8")
    print(out, len(rows))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
