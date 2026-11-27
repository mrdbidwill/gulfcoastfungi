"""iNaturalist API helpers shared by the data tools. Every request goes through tools/throttle.py."""

import urllib.parse

from tools.throttle import Throttle

API = "https://api.inaturalist.org/v1/"
FUNGI = 47170
throttle = Throttle(interval=1.0)


def get(path, **params):
    query = urllib.parse.urlencode(params, safe=":,()", quote_via=urllib.parse.quote) if params else ""
    return throttle.get_json(API + path + ("?" + query if query else ""))


def count_fungi(place_id=None, **extra):
    """Verifiable Fungi observations (optionally in one place, with extra filters): the API's total_results."""
    params = {"iconic_taxa": "Fungi", "verifiable": "true", "per_page": 0, **extra}
    if place_id is not None:
        params["place_id"] = place_id
    return get("observations", **params)["total_results"]
