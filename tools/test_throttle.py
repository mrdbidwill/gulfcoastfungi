"""Run: python3 -m unittest discover -s tools -t .   (CI runs it too)."""

import io
import re
import unittest
import urllib.error
from pathlib import Path

from tools.throttle import Throttle, TooManyRequests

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
    def make(self, replies):
        clock = FakeClock()
        seen = []

        def opener(request, timeout):
            seen.append(request)
            r = replies.pop(0)
            if isinstance(r, Exception):
                raise r
            return Response(r)

        return Throttle(interval=1.0, opener=opener, sleep=clock.sleep, clock=clock), clock, seen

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
            if path.suffix not in (".py", ".js") or any(p in path.parts for p in (".venv", "node_modules", ".git")):
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel in ("tools/throttle.py", "tools/test_throttle.py"):
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if NETWORK_CALL.search(line):
                    offenders.append(f"{rel}:{n}: {line.strip()}")
        self.assertEqual(offenders, [])
