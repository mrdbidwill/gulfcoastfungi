"""Run: python3 -m unittest discover -s tools -t .   (CI runs it too)."""

import io
import re
import unittest
import unittest.mock
import urllib.error
from pathlib import Path

from tools import inat
from tools.throttle import RequestCap, Throttle, TooManyRequests

ROOT = Path(__file__).resolve().parent.parent
NETWORK_CALL = re.compile(r"\b(urlopen|requests\.(get|post|put|delete|head|Session)|httpx\.|fetch\(|XMLHttpRequest)")


class FakeClock:
    def __init__(self):
        self.now, self.slept = 0.0, []

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.slept.append(s)
        self.now += s


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def http_error(code):
    return urllib.error.HTTPError("https://x", code, "err", {}, io.BytesIO())


class ThrottleTest(unittest.TestCase):
    def make(self, replies, limit=None):
        clock = FakeClock()
        seen = []

        def opener(request, timeout):
            seen.append(request)
            r = replies.pop(0)
            if isinstance(r, Exception):
                raise r
            return Response(r)

        return Throttle(interval=1.0, limit=limit, opener=opener, sleep=clock.sleep, clock=clock), clock, seen

    def test_one_request_per_second_with_user_agent(self):
        t, clock, seen = self.make([b'{"a": 1}', b'{"a": 2}', b'{"a": 3}'])
        self.assertEqual([t.get_json("https://x")["a"] for _ in range(3)], [1, 2, 3])
        self.assertEqual(clock.slept, [1.0, 1.0])
        self.assertIn("gulfcoastfungi.com", seen[0].get_header("User-agent"))

    def test_429_stops_without_retry(self):
        t, _, seen = self.make([http_error(429), b"{}"])
        with self.assertRaises(TooManyRequests):
            t.get_json("https://x")
        self.assertEqual(len(seen), 1)

    def test_server_error_retried_through_the_throttle(self):
        t, clock, seen = self.make([http_error(503), b'{"ok": true}'])
        self.assertTrue(t.get_json("https://x")["ok"])
        self.assertEqual((len(seen), clock.slept), (2, [1.0]))

    def test_cap_stops_before_the_next_request(self):
        t, _, seen = self.make([b"{}", b"{}", b"{}"], limit=2)
        t.get_json("https://x")
        t.get_json("https://x")
        with self.assertRaises(RequestCap):
            t.get_json("https://x")
        self.assertEqual(len(seen), 2)

    def test_inaturalist_pace(self):
        """WORKSPACE.md R8 iNaturalist pace: one request every 3 seconds, at most 1,000 a run."""
        self.assertEqual((inat.throttle.interval, inat.throttle.limit), (3.0, 1000))

    def test_client_error_not_retried(self):
        t, _, seen = self.make([http_error(404)])
        with self.assertRaises(urllib.error.HTTPError):
            t.get_json("https://x")
        self.assertEqual(len(seen), 1)


class OneThrottle(unittest.TestCase):
    def test_no_other_network_calls_in_the_repository(self):
        """Every call to someone else's service goes through tools/throttle.py (CLAUDE.md, quality bar)."""
        offenders = []
        for path in ROOT.rglob("*"):
            skip = (".venv", "node_modules", ".git", ".browsers")  # .browsers: tools/a11y's test browser
            if path.suffix not in (".py", ".js") or any(p in path.parts for p in skip):
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel in ("tools/throttle.py", "tools/test_throttle.py"):
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if NETWORK_CALL.search(line):
                    offenders.append(f"{rel}:{n}: {line.strip()}")
        self.assertEqual(offenders, [])


class ProgressKept(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.dir = Path(tempfile.mkdtemp())
        self.patch = unittest.mock.patch.object(inat, "HELD", self.dir)
        self.patch.start()

    def tearDown(self):
        import shutil

        self.patch.stop()
        shutil.rmtree(self.dir)

    def test_finished_items_survive_a_new_run_and_finish_clears_them(self):
        first = inat.Progress("job")
        first["AL|Baldwin County"] = {"dna_its": 46}
        again = inat.Progress("job")
        self.assertIn("AL|Baldwin County", again)
        self.assertEqual(again["AL|Baldwin County"], {"dna_its": 46})
        again.finish()
        self.assertNotIn("AL|Baldwin County", inat.Progress("job"))

    def test_an_old_job_starts_over(self):
        import datetime
        import json

        old = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
        (self.dir / "job_progress.json").write_text(json.dumps({"started": old, "items": {"x": 1}}))
        p = inat.Progress("job")
        self.assertNotIn("x", p)
        self.assertEqual(p.started, datetime.date.today())
