"""Figures for the home page card "Tammy got here first": iNaturalist user tammy319's fungi observations and DNA
barcodes, and Baldwin County's (place 481) barcodes from everyone. Eight requests at one every 3 seconds (R8
iNaturalist pace, tools/inat.py). She is found by her user number, which stays when a login changes.

The first file, of 2026-11-03, holds the figures the card was written from, less two: the species count (the card's
30 was counted in a way not recorded; by iNaturalist's rank "species" it was 29 on 2026-12-17, the other four being two
complexes, a section and a subgenus) and the fungi barcoded only by her (first counted 2026-12-17).

Usage (from the repository folder): python3 -m tools.inat_observer_counts
    -> data/held/new/inat_tammy319_<date>.csv   (tools/monthly_refresh.py checks and publishes it)
"""

import datetime

from tools import counts
from tools.inat import count_fungi, get

USER_ID = 3924138  # tammy319
BALDWIN = 481
ITS = {"field:DNA Barcode ITS": ""}
FIRST_ITS = 99586648  # the wood ear, Foley, 2021-10-27, named on the card


def barcoded_taxa(**who):
    """Taxa with an ITS barcode in Baldwin County: {taxon id: is it a species (or a rank below)}."""
    params = {"iconic_taxa": "Fungi", "verifiable": "true", "place_id": BALDWIN, "per_page": 500, **who, **ITS}
    d = get("observations/species_counts", **params)
    if d["total_results"] > len(d["results"]):
        raise SystemExit("more taxa than one page of species counts: stopping so the card is never wrong")
    return {r["taxon"]["id"]: r["taxon"]["rank_level"] <= 10 for r in d["results"]}


def main(date=None):
    today = datetime.date.today().isoformat()
    hers = {"user_id": USER_ID}
    mine, others = barcoded_taxa(**hers), barcoded_taxa(not_user_id=USER_ID)
    only_hers = {t: is_species for t, is_species in mine.items() if t not in others}
    first = get("observations", order_by="observed_on", order="asc", per_page=1, iconic_taxa="Fungi", **hers, **ITS)
    values = {
        "fungi_verifiable": count_fungi(**hers),
        "fungi_in_baldwin": count_fungi(BALDWIN, **hers),
        "its": count_fungi(**hers, **ITS),
        "its_in_baldwin": count_fungi(BALDWIN, **hers, **ITS),
        "baldwin_its_all_users": count_fungi(BALDWIN, **ITS),
        "taxa_with_its_in_baldwin": len(mine),
        "taxa_only_hers": len(only_hers),
        "species_only_hers": sum(only_hers.values()),
        "first_its_observation": first["results"][0]["id"],
    }
    rows = [{"measure": m, "value": v, "read_on": today} for m, v in values.items()]
    counts.write(counts.TAMMY, date or today, rows)


if __name__ == "__main__":
    main()
