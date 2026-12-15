"""The one way any code in this repository calls someone else's service (WORKSPACE.md R8; CLAUDE.md, "Quality bar").

- One request per interval for the whole run (default 1 per second). iNaturalist is slower by the workspace's
  iNaturalist pace (WORKSPACE.md R8, 2026-12-09): one request every 3 seconds and at most 1,000 a run; tools/inat.py.
- An optional cap on requests per run: reaching it stops the run with a message (RequestCap); nothing is sent past it.
- A descriptive User-Agent naming the site.
- HTTP 429 (too many requests) stops the run at once; it is never retried.
- A network failure or a server error (5xx) is retried twice, each retry still waiting its turn here.

tests: tools/test_throttle.py. A test there fails if any other file in the repository opens a network connection.
"""

import json
import sys
import time
import urllib.error
import urllib.request

USER_AGENT = "GulfCoastFungi-tools/2.0 (+https://gulfcoastfungi.com; contact@gulfcoastfungi.com)"


class TooManyRequests(SystemExit):
    """Raised on HTTP 429: the run stops (R8)."""


class RequestCap(SystemExit):
    """Raised before a request past the run's cap: the run stops (R8 iNaturalist pace (b))."""


class Throttle:
    def __init__(
        self,
        interval=1.0,
        user_agent=USER_AGENT,
        retries=2,
        limit=None,
        opener=urllib.request.urlopen,
        sleep=time.sleep,
        clock=time.monotonic,
    ):
        self.interval, self.user_agent, self.retries, self.limit = interval, user_agent, retries, limit
        self._open, self._sleep, self._clock = opener, sleep, clock
        self._last = None
        self.count = 0

    def _wait_turn(self):
        if self._last is not None:
            wait = self.interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
        self._last = self._clock()

    def get_bytes(self, url, timeout=60):
        request = urllib.request.Request(url, headers={"User-Agent": self.user_agent, "Accept": "application/json"})
        for attempt in range(self.retries + 1):
            if self.limit is not None and self.count >= self.limit:
                raise RequestCap(f"Reached the cap of {self.limit} requests for this run: stopping (R8)")
            self._wait_turn()
            self.count += 1
            try:
                with self._open(request, timeout=timeout) as response:  # R8-throttle: the only network call
                    return response.read()
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    raise TooManyRequests(f"HTTP 429 from {url}: stopping (R8)") from e
                if e.code < 500 or attempt == self.retries:
                    raise
            except urllib.error.URLError:
                if attempt == self.retries:
                    raise
            print(f"retrying {url}", file=sys.stderr)
        raise RuntimeError("unreachable")

    def get_json(self, url, timeout=60):
        return json.loads(self.get_bytes(url, timeout=timeout))
