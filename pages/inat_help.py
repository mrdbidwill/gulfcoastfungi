"""The iNaturalist Help page (Will, 2026-11-08): how to search anyone's iNaturalist observations by address pieces,
a link builder (static/js/inat-help.js) and a searchable list of the observation fields used on Fungi.

Facts about the address pieces come from iNaturalist's Help article "How to use iNaturalist Search URLs"; pieces
marked api_only are in iNaturalist's API documentation but not in that article. Every example search was run against
the API on HELP_TESTED (tools/inat_help_check.py). Re-check both when the page changes.
"""

import re
import urllib.parse

from .data import field_list

HELP_TESTED = "2026-11-08"
FIELD_MIN = 50
# 7460 "Eating: (Interaction)": animal-interaction field, kept off the page.
# 1229 "Hábitat": the API counts it together with "Habitat" (its Fungi count exceeded its own total), so its link
# would return "Habitat" observations.
SKIP_FIELDS = {7460, 1229}
# The list is refreshed unattended, and this site says nothing about eating fungi (CLAUDE.md): a field whose name or
# description does is left out. Read and kept: 7461 "Parasitizing: (Interaction)", about parasites, and 11445
# "Landscape Burn Severity: Tree Leaves", leaves consumed by fire.
EATING = re.compile(
    r"\b(\w*edib\w*|uneaten|foods?|culinary|palatab\w*|comestible\w*|consum\w*|eat|eats|eating|eaten|ingest\w*|cook\w*|recipes?|tast(e|es|ed|ing|y)|delicious|"
    r"psychedelic\w*|psychoactive|magic mushrooms?|psilocybin|hallucinogen\w*)\b",
    re.IGNORECASE,
)
READ_AND_KEPT = {7461, 11445}
KIND = {
    "text": "text",
    "numeric": "number",
    "dna": "DNA sequence",
    "taxon": "taxon number",
    "date": "date",
    "datetime": "date and time",
    "time": "time",
    "location": "location",
}
EXPLORE = "https://www.inaturalist.org/observations?"


def field_query(name):
    """Address piece for "has this field"."""
    return "field:" + urllib.parse.quote(name, safe="()")


# (to find, piece, notes, try-it query or None, API-only?)
PIECES = [
    (
        "Who",
        [
            (
                "One observer",
                "user_id=LOGIN",
                "Their iNaturalist login (the name in their profile address) or their user number.",
                None,
                False,
            ),
            (
                "Several observers",
                "user_id=LOGIN1,LOGIN2",
                "Logins or numbers, separated by commas, not a mix of the two.",
                None,
                False,
            ),
            ("Leave an observer out", "not_user_id=LOGIN", "", None, False),
            (
                "Observations someone identified",
                "ident_user_id=LOGIN",
                "Any current identification by that person, whether or not it agrees with the community's.",
                None,
                False,
            ),
        ],
    ),
    (
        "What",
        [
            (
                "A taxon by name",
                "taxon_name=Amanita",
                "One scientific or common name; leave out words like genus or species. A common name shared by several taxa returns only the first one found. A misspelled name, or one iNaturalist does not have, returns every taxon.",
                "taxon_name=Amanita&place_id=481",
                False,
            ),
            (
                "A taxon by number",
                "taxon_id=47170",
                "The number is in the taxon page's address: inaturalist.org/taxa/47170-Fungi. 47170 is Fungi (lichens included).",
                "taxon_id=47170&place_id=481",
                False,
            ),
            (
                "Several taxa",
                "taxon_ids=47170,47685",
                "47685 is Mycetozoa (most slime molds).",
                "taxon_ids=47170,47685&place_id=481",
                False,
            ),
            (
                "Leave a taxon out",
                "without_taxon_id=54743",
                "Removes that taxon and everything below it. 54743 is the class Lecanoromycetes.",
                "taxon_id=47170&without_taxon_id=54743&place_id=481",
                False,
            ),
            (
                "Identified only to one level",
                "rank=genus",
                "Observations whose current name is a genus (not yet a species). Also hrank (that level or lower) and lrank (that level or higher).",
                "taxon_id=47170&rank=genus&place_id=481",
                True,
            ),
        ],
    ),
    (
        "Where",
        [
            (
                "A place",
                "place_id=481",
                "To find a place's number, choose the place in Explore's location box; the number appears after place_id= in the address. 481 is Baldwin County, Alabama; 19 is Alabama; 1 is the United States. place_id=any means anywhere.",
                "taxon_id=47170&place_id=481",
                False,
            ),
            ("Leave a place out", "not_in_place=NUMBER", "", None, False),
            (
                "A circle on the map",
                "lat=30.52&lng=-87.90&radius=10",
                "Radius in kilometers. This example is 10 km around Fairhope.",
                "taxon_id=47170&lat=30.52&lng=-87.90&radius=10",
                False,
            ),
            (
                "A box on the map",
                "swlat=..&swlng=..&nelat=..&nelng=..",
                "Latitude and longitude of the southwest and northeast corners.",
                None,
                False,
            ),
            (
                "Words in the locality",
                "q=Weeks%20Bay&search_on=place",
                "Searches the place name shown on the observation.",
                "taxon_id=47170&q=Weeks%20Bay&search_on=place",
                False,
            ),
        ],
    ),
    (
        "When",
        [
            (
                "Observed between two dates",
                "d1=2026-06-01&d2=2026-09-30",
                "Year-month-day. For one day, use the same date twice. A time can be added: d1=2025-10-25T10:00-05:00 (-05:00 is Central Daylight Time; -06:00 in winter).",
                "taxon_id=47170&place_id=481&d1=2026-06-01&d2=2026-09-30",
                False,
            ),
            (
                "Months of any year",
                "month=6,7,8",
                "Also year=2025,2026; day=21 (day of the month); hour=6,7.",
                "taxon_id=47170&place_id=481&month=6,7,8",
                False,
            ),
            (
                "Added to iNaturalist between dates",
                "created_d1=2026-11-01&created_d2=2026-11-08",
                "The upload date, not the date observed.",
                "taxon_id=47170&place_id=481&created_d1=2026-11-01&created_d2=2026-11-08",
                True,
            ),
        ],
    ),
    (
        "Fields, tags and text",
        [
            (
                "Has a field, any value",
                "field:DNA%20Barcode%20ITS",
                "Field name exactly as iNaturalist spells it (the list below has them). In the name, a space becomes %20, # becomes %23 and % becomes %25; the builder above does this for you.",
                "taxon_id=47170&place_id=481&field:DNA%20Barcode%20ITS",
                False,
            ),
            (
                "Has a field with one value",
                "field:Provisional%20Species%20Name=VALUE",
                "The whole value, not part of it; capital letters do not matter (tested "
                + HELP_TESTED
                + "). Fields that hold a taxon take its number.",
                None,
                False,
            ),
            (
                "Lacks a field",
                "without_field=DNA%20Barcode%20ITS",
                "iNaturalist's help article says this one is not implemented, but it worked on " + HELP_TESTED + ".",
                "taxon_id=47170&place_id=481&without_field=DNA%20Barcode%20ITS",
                False,
            ),
            ("A tag", "q=WORD&search_on=tags", "Tags are words the observer attached to the observation.", None, False),
            (
                "Words in the notes",
                "q=WORD&search_on=description",
                "Without search_on, q searches notes, tags, taxon names and locality together. Comments and identification remarks cannot be searched.",
                None,
                False,
            ),
            (
                "A project",
                "project_id=NAME",
                "The project's address name (from its page address) or number; the example is The MycoMap Network, everywhere. not_in_project=NAME leaves one out.",
                "project_id=the-mycomap-network&place_id=any",
                False,
            ),
        ],
    ),
    (
        "Quality and other",
        [
            (
                "Research grade only",
                "quality_grade=research",
                "Research Grade: has a date, a location and a photo or sound, is wild, and more than two-thirds of identifiers agree on a species (or on a genus or other level below family, and vote that it is as good as it can be). Needs ID: has all that but no agreement yet. Casual: missing a date, location, photo or sound, not wild, or voted Casual by the community (for example, date or location not accurate). Other values: needs_id, casual, any.",
                "taxon_id=47170&place_id=481&quality_grade=research",
                False,
            ),
            (
                "Include casual observations",
                "verifiable=any",
                "Explore shows only Research Grade and Needs ID unless told otherwise.",
                None,
                False,
            ),
            (
                "With or without photos",
                "photos=true",
                "photos=false for none; sounds=true for sound recordings.",
                None,
                False,
            ),
            (
                "Particular observations",
                "id=NUMBER1,NUMBER2&verifiable=any&place_id=any",
                "Observation numbers, separated by commas. The last two pieces keep casual or out-of-area ones from being hidden.",
                None,
                False,
            ),
            (
                "Sort",
                "order_by=observed_on&order=asc",
                "asc is oldest first, desc newest first. Also order_by=created_at (date added), updated_at (last edited), random.",
                None,
                False,
            ),
        ],
    ),
]

# (title, short explanation or "", query)
READY = [
    (
        "Fungi in Baldwin County with an ITS barcode",
        "ITS is the standard fungal DNA barcode.",
        "taxon_id=47170&place_id=481&field:DNA%20Barcode%20ITS",
    ),
    (
        "Fungi in Baldwin County with a provisional species name",
        "A working name for a species not yet formally named.",
        "taxon_id=47170&place_id=481&field:Provisional%20Species%20Name",
    ),
    ("Fungi in Baldwin County with a voucher number", "", "taxon_id=47170&place_id=481&field:Voucher%20Number(s)"),
    (
        "Fungi in Baldwin County, Research Grade, no ITS barcode yet",
        "",
        "taxon_id=47170&place_id=481&quality_grade=research&without_field=DNA%20Barcode%20ITS",
    ),
    (
        "Amanita in Baldwin County, June through September",
        "Any year.",
        "taxon_name=Amanita&place_id=481&month=6,7,8,9",
    ),
]


def left_out(f):
    mentions = EATING.search(f"{f['name']} {f['description']}".replace("_", " "))
    return f["id"] in SKIP_FIELDS or (bool(mentions) and f["id"] not in READ_AND_KEPT)


def context():
    data = field_list()
    used = sorted((f for f in data["fields"] if f["fungi_count"] >= FIELD_MIN), key=lambda f: -f["fungi_count"])
    fields = [f for f in used if not left_out(f)]
    rows = []
    for f in fields:
        full = f["description"].strip().replace("\n", " ")
        short = full if len(full) <= 160 else full[:157].rstrip() + "…"
        rows.append(
            {
                "id": f["id"],
                "name": f["name"],
                "kind": KIND.get(f["datatype"], f["datatype"]),
                "count": f["fungi_count"],
                "description": short,
                "search": (f["name"] + " " + full).lower(),
                "link": EXPLORE + "taxon_id=47170&" + field_query(f["name"]),
            }
        )
    groups = [
        (
            group,
            [
                {"find": a, "piece": b, "note": c, "link": EXPLORE + q if q else "", "api": api}
                for a, b, c, q, api in rows_
            ],
        )
        for group, rows_ in PIECES
    ]
    keywords = data.get("keywords", [])
    return {
        "fields": rows,
        "groups": groups,
        "ready": [{"title": t, "note": n, "link": EXPLORE + q} for t, n, q in READY],
        "keyword_count": len(keywords),
        "keywords_first": ", ".join(keywords[:5]),
        "min_values": data.get("min_values", 0),
        "field_min": FIELD_MIN,
        "left_out": len(used) - len(fields),
        "first_read": data["first_read"],
        "date": data["date"],
        "tested": HELP_TESTED,
    }
