"""Checks every example search on /data/inat-help/ against the iNaturalist API, and the facts the page states
(taxon and place numbers, the project name, that without_field works, and that field values ignore capital letters).
About 60 requests at 1 a second (tools/throttle.py).

Usage (from the repository folder): python3 -m tools.inat_help_check PAGE.html
    PAGE.html: the page saved from the site (or the site's address, fetched through the same throttle)
"""

import html
import re
import sys
import urllib.parse

from tools.inat import get, throttle


def count(query):
    return get("observations", **dict(urllib.parse.parse_qsl(query + "&per_page=0", keep_blank_values=True)))[
        "total_results"
    ]


def main(source):
    if source.startswith("https://"):
        page = throttle.get_bytes(source).decode("utf-8")
    else:
        with open(source, encoding="utf-8") as f:
            page = f.read()
    links = sorted(set(re.findall(r'href="https://www\.inaturalist\.org/observations\?([^"]+)"', page)))
    for q in links:
        q = html.unescape(q)
        if "LOGIN" not in q:
            print(count(q), q, flush=True)
    print("--- facts")
    for t in (47170, 47685, 54743):
        r = get(f"taxa/{t}")["results"][0]
        print("taxon", t, r["name"], r["rank"])
    for p in (481, 19, 1):
        print("place", p, get(f"places/{p}")["results"][0]["display_name"])
    r = get("projects/the-mycomap-network")["results"]
    print("project", r[0]["id"], r[0]["title"])
    base = "taxon_id=47170&place_id=481&verifiable=true"
    total = count(base)
    with_its = count(base + "&field:DNA%20Barcode%20ITS")
    without_its = count(base + "&without_field=DNA%20Barcode%20ITS")
    print("without_field:", total, with_its, without_its, "sum ok" if with_its + without_its == total else "MISMATCH")
    o = get("observations", taxon_id=47170, per_page=1, order_by="id", **{"field:Provisional Species Name": ""})
    value = next(x["value"] for x in o["results"][0]["ofvs"] if x["name"] == "Provisional Species Name")
    for v in (value, value.lower()):
        print(
            "value", repr(v), "->", count("taxon_id=47170&field:Provisional%20Species%20Name=" + urllib.parse.quote(v))
        )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
