"""Run: python3 -m unittest discover -s tools -t .   (CI runs it too)."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import compare_counts, counts, monthly_refresh
from tools.throttle import RequestCap


def county(name, obs, its):
    return {"state": "AL", "county": name, "place_id": "1", "fungi_verifiable": str(obs), "dna_its": str(its)}


class Checks(unittest.TestCase):
    old = [county("Baldwin County", 5000, 46), county("Bibb County", 300, 0)]

    def found(self, *new):
        return counts.problems(counts.COUNTIES, self.old, list(new))

    def test_a_normal_month_passes(self):
        self.assertEqual(self.found(county("Baldwin County", 5200, 90), county("Bibb County", 299, 2)), [])

    def test_wrong_counts_are_found(self):
        bibb = county("Bibb County", 300, 0)
        self.assertEqual(len(self.found(county("Baldwin County", 5200, 90))), 1)  # a place missing
        self.assertEqual(len(self.found(county("Baldwin County", 0, 0), bibb)), 2)  # place gone from iNaturalist
        self.assertEqual(len(self.found(county("Baldwin County", 22_000_000, 46), bibb)), 1)  # place ignored
        self.assertEqual(len(self.found(county("Baldwin County", 5200, 5200), bibb)), 1)  # field ignored

    def test_the_kept_files_agree_with_each_other(self):
        for kind in (counts.STATES, counts.COUNTIES):
            kept = counts.files(kind)
            self.assertEqual(counts.day(kept[0]), "2026-11-03")  # the baseline is never removed
            places = counts.by_place(kind, counts.read(kept[0])).keys()
            for path in kept:
                self.assertEqual(counts.by_place(kind, counts.read(path)).keys(), places, path.name)

    def test_changes_between_two_files(self):
        new = [county("Baldwin County", 5200, 50), county("Bibb County", 310, 9)]
        self.assertEqual(
            compare_counts.changes(counts.COUNTIES, self.old, new),
            [("AL Bibb County", 0, 9, 300, 310), ("AL Baldwin County", 46, 50, 5000, 5200)],
        )


class Monthly(unittest.TestCase):
    """The refresh in an empty folder, with the collecting, git, deploy and notification replaced."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        held = self.data / "held"
        for target, name, value in (
            (counts, "DATA", self.data),
            (counts, "NEW", held / "new"),
            (monthly_refresh, "DATA", self.data),
            (monthly_refresh, "PUBLISHED", held / "published.txt"),
            (monthly_refresh, "BATCH", held / "started.txt"),
        ):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.calls = {}
        for name in ("run", "commit", "wait_for", "notify"):
            p = mock.patch.object(monthly_refresh, name)
            self.calls[name] = p.start()
            self.addCleanup(p.stop)
        self.its = 5
        self.collected = []
        jobs = {kind: lambda date, kind=kind: self.collect(kind, date) for kind in (counts.STATES, counts.COUNTIES)}
        p = mock.patch.object(monthly_refresh, "COLLECT", jobs)
        p.start()
        self.addCleanup(p.stop)
        for kind in jobs:
            counts.write(kind, "2020-01-01", self.rows(kind, 5)).rename(self.data / f"{kind}_2020-01-01.csv")

    def rows(self, kind, its):
        if kind == counts.COUNTIES:
            return [county("Baldwin County", 5000, its)]
        values = {"fungi_verifiable": 5000, "fungi_research_grade": 900, "dna_its": its, "dna_lsu": 0}
        return [{"place": "Alabama", "country": "US", "gulf": "True", "place_id": "19", **values}]

    def collect(self, kind, date):
        self.collected.append(kind)
        counts.write(kind, date, [{**r, "read_on": date} for r in self.rows(kind, self.its)])

    def start(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            monthly_refresh.main()

    def test_publishes_once_a_month_and_keeps_the_old_files(self):
        self.start()
        self.start()
        self.assertEqual(self.collected, [counts.STATES, counts.COUNTIES])
        self.assertEqual([len(counts.files(k)) for k in (counts.STATES, counts.COUNTIES)], [2, 2])
        self.assertEqual(self.calls["run"].mock_calls[-1], mock.call("deploy/deploy.sh", "--data"))
        self.assertEqual(self.calls["wait_for"].call_count, 3)  # the network, then the two live pages

    def test_wrong_counts_are_not_published_or_fetched_again(self):
        self.its = 4900
        self.start()
        self.start()
        self.assertEqual(self.collected, [counts.STATES, counts.COUNTIES])
        self.assertEqual(len(counts.files(counts.STATES)), 1)
        self.calls["commit"].assert_not_called()
        self.assertIn("look wrong", self.calls["notify"].call_args[0][0])

    def test_the_request_cap_waits_for_tomorrow_quietly(self):
        with mock.patch.dict(monthly_refresh.COLLECT, {counts.COUNTIES: mock.Mock(side_effect=RequestCap("cap"))}):
            self.start()
        self.calls["commit"].assert_not_called()
        self.calls["notify"].assert_not_called()

    def test_a_refresh_begun_last_month_is_finished_first(self):
        monthly_refresh.BATCH.write_text("2020-03-31\n")
        self.start()
        self.assertEqual([p.name[-14:-4] for p in counts.files(counts.COUNTIES)], ["2020-01-01", "2020-03-31"])
        self.assertEqual(monthly_refresh.PUBLISHED.read_text().strip(), "2020-03")
        self.start()
        self.assertEqual(len(counts.files(counts.COUNTIES)), 3)

    def test_an_unexpected_error_is_notified(self):
        self.calls["commit"].side_effect = KeyError("x")
        self.start()
        self.assertIn("tries again tomorrow", self.calls["notify"].call_args[0][0])

    def test_a_failed_deploy_is_tried_again(self):
        self.calls["run"].side_effect = [None, monthly_refresh.Stop("deploy failed"), None, None]
        self.start()
        self.assertFalse(monthly_refresh.PUBLISHED.exists())
        self.start()
        self.assertTrue(monthly_refresh.PUBLISHED.exists())
        self.assertEqual(len(self.collected), 2)

    def test_a_count_is_never_overwritten(self):
        with contextlib.redirect_stdout(io.StringIO()):
            counts.write(counts.STATES, "2020-02-01", self.rows(counts.STATES, 5))
            with self.assertRaises(FileExistsError):
                counts.write(counts.STATES, "2020-02-01", self.rows(counts.STATES, 6))


if __name__ == "__main__":
    unittest.main()
