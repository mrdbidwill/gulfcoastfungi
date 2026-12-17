"""iNaturalist API helpers shared by the data tools. Every request goes through tools/throttle.py.

The workspace's iNaturalist pace (WORKSPACE.md R8, 2026-12-09; shared DECISIONS.md 2026-12-09 (15:25)): one request
every 3 seconds, at most 1,000 a run, and one iNaturalist job at a time (a lock file; a second job stops at once).
Jobs longer than 1,000 requests keep their progress (Progress below) and carry on when run again.
"""

import datetime
import fcntl
import json
import urllib.parse

from tools.paths import HELD, ROOT
from tools.throttle import Throttle

API = "https://api.inaturalist.org/v1/"
FUNGI = 47170
INTERVAL = 3.0
PER_RUN = 1000
LOCK = ROOT / ".inat.lock"
throttle = Throttle(interval=INTERVAL, limit=PER_RUN)
_lock = []


def _one_job():
    """Hold the lock for the rest of the run; stop if another iNaturalist job holds it."""
    if _lock:
        return
    f = LOCK.open("w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        raise SystemExit("Another iNaturalist job is running: one at a time (R8). Try again when it ends.") from None
    _lock.append(f)


def get_url(url):
    _one_job()
    return throttle.get_json(url)


def get_text(url):
    """A web page through the same throttle (counts toward the run's cap)."""
    _one_job()
    return throttle.get_bytes(url).decode("utf-8")


def get(path, **params):
    query = urllib.parse.urlencode(params, safe=":,()", quote_via=urllib.parse.quote) if params else ""
    return get_url(API + path + ("?" + query if query else ""))


def count_fungi(place_id=None, **extra):
    """Verifiable Fungi observations (optionally in one place, with extra filters): the API's total_results."""
    params = {"iconic_taxa": "Fungi", "verifiable": "true", "per_page": 0, **extra}
    if place_id is not None:
        params["place_id"] = place_id
    return get("observations", **params)["total_results"]


class Progress:
    """A long job's finished items, saved after each one in data/held/<name>_progress.json, so a run that stops at
    the cap (or on HTTP 429, or a crash) carries on where it stopped when run again. A job started more than
    MAX_AGE days ago starts over, so one output never mixes old and new counts."""

    MAX_AGE = 14

    def __init__(self, name):
        self.path = HELD / f"{name}_progress.json"
        today = datetime.date.today()
        data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        started = datetime.date.fromisoformat(data.get("started", today.isoformat()))
        if (today - started).days > self.MAX_AGE:
            data, started = {}, today
        self.started, self.items = started, data.get("items", {})
        if self.items:
            print(f"carrying on: {len(self.items)} done since {started.isoformat()}", flush=True)

    def __contains__(self, key):
        return key in self.items

    def __getitem__(self, key):
        return self.items[key]

    def __setitem__(self, key, value):
        self.items[key] = value
        HELD.mkdir(exist_ok=True)
        body = {"started": self.started.isoformat(), "items": self.items}
        part = self.path.with_suffix(".part")  # replaced in one step, so a crash never leaves half a file
        part.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
        part.replace(self.path)

    def finish(self):
        self.path.unlink(missing_ok=True)
