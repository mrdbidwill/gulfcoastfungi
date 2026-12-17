"""Run: python3 -m unittest discover -s tools -t .   (CI runs it too)."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import compare_counts, counts, monthly_refresh
from tools.throttle import RequestCap


def county(name, obs, its):
    return {"state": "AL", "county": name, "place_id": "1", "fungi_verifiable": str(obs), "dna_its": str(its)}


TAMMY = {
    "fungi_verifiable": 1444,
    "fungi_in_baldwin": 1438,
    "its": 44,
    "its_in_baldwin": 44,
    "baldwin_its_all_users": 51,
    "taxa_with_its_in_baldwin": 33,
    "taxa_only_hers": 31,
    "species_only_hers": 27,
    "first_its_observation": 99586648,
}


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

    def test_field_list_checks(self):
        def field(fid, n):
            return {"id": fid, "name": f"Field {fid}", "fungi_count": n}

        old = [field(i, 1000) for i in range(20)]
        self.assertEqual(counts.field_problems(old, [*old[1:], field(99, 800)]), [])  # one gone, one new
        self.assertEqual(len(counts.field_problems(old, old[5:])), 1)  # a quarter gone
        self.assertEqual(len(counts.field_problems(old, [field(0, 23_000_000), *old[1:]])), 1)  # the filter ignored
        self.assertEqual(len(counts.field_problems(old, [*old, field(99, 23_000_000)])), 1)

    def test_tammy_checks(self):
        def rows(**change):
            return [{"measure": m, "value": str(v)} for m, v in (TAMMY | change).items()]

        self.assertEqual(counts.tammy_problems(rows(), rows(its=46, its_in_baldwin=46)), [])
        self.assertEqual(len(counts.tammy_problems(rows(), rows(its_in_baldwin=60))), 2)  # "60 of its 51"
        self.assertEqual(len(counts.tammy_problems(rows(), rows(first_its_observation=1))), 1)
        self.assertEqual(len(counts.tammy_problems(rows(), rows(fungi_verifiable=23_000_000))), 1)

    def test_tammy_figures_held_back_alone(self):
        """A test of the monthly job lives in Monthly; this checks the job's table of what may be held back."""
        from tools import monthly_refresh

        self.assertEqual(set(monthly_refresh.HELD_ALONE), {counts.FIELDS, counts.TAMMY})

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
            (monthly_refresh, "HELD", held),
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
        kinds = tuple(counts.KEYS)
        jobs = {kind: lambda date, kind=kind: self.collect(kind, date) for kind in kinds}
        p = mock.patch.object(monthly_refresh, "COLLECT", jobs)
        p.start()
        self.addCleanup(p.stop)
        for kind in jobs:
            self.write(kind, "2020-01-01", self.rows(kind, 5))
            (counts.NEW / counts.file_name(kind, "2020-01-01")).rename(self.data / counts.file_name(kind, "2020-01-01"))

    def write(self, kind, date, rows):
        if kind != counts.FIELDS:
            counts.write(kind, date, rows)
            return
        (counts.NEW / counts.file_name(kind, date)).write_text(json.dumps({"fields": rows}))
        (counts.NEW / f"inat_field_descriptions_{date}.json").write_text("{}")

    def rows(self, kind, its):
        if kind == counts.COUNTIES:
            return [county("Baldwin County", 5000, its)]
        if kind == counts.FIELDS:
            return [{"id": 1, "name": "DNA Barcode ITS", "fungi_count": 5}]
        if kind == counts.TAMMY:
            values = TAMMY | {"its": its, "its_in_baldwin": min(its, 44), "fungi_verifiable": max(its * 10, 1444)}
            return [{"measure": m, "value": str(v)} for m, v in values.items()]
        values = {"fungi_verifiable": 5000, "fungi_research_grade": 900, "dna_its": its, "dna_lsu": 0}
        return [{"place": "Alabama", "country": "US", "gulf": "True", "place_id": "19", **values}]

    def collect(self, kind, date):
        self.collected.append(kind)
        self.write(kind, date, [{**r, "read_on": date} for r in self.rows(kind, self.its)])

    def start(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            monthly_refresh.main()

    def test_publishes_once_a_month_and_keeps_the_old_files(self):
        self.start()
        self.start()
        self.assertEqual(self.collected, list(monthly_refresh.COLLECT))
        self.assertEqual([len(counts.files(k)) for k in monthly_refresh.COLLECT], [2, 2, 2, 2])
        today = monthly_refresh.datetime.date.today()
        self.assertTrue((monthly_refresh.HELD / f"inat_field_descriptions_{today}.json").exists())
        self.assertEqual(self.calls["run"].mock_calls[-1], mock.call("deploy/deploy.sh", "--data"))
        self.assertEqual(self.calls["wait_for"].call_count, 5)  # the network, then the four live pages

    def test_wrong_counts_are_not_published_or_fetched_again(self):
        self.its = 4900
        self.start()
        self.start()
        self.assertEqual(self.collected, list(monthly_refresh.COLLECT))
        self.assertEqual(len(counts.files(counts.STATES)), 1)
        self.calls["commit"].assert_not_called()
        self.assertIn("look wrong", self.calls["notify"].call_args[0][0])

    def test_a_wrong_field_list_is_held_back_alone(self):
        with mock.patch.dict(monthly_refresh.CHECK, {counts.FIELDS: lambda old, new: ["ITS: 5 -> 0"]}):
            self.start()
        self.assertEqual([len(counts.files(k)) for k in monthly_refresh.COLLECT], [2, 2, 1, 2])
        self.assertTrue(monthly_refresh.PUBLISHED.exists())
        self.assertIn("held back: ITS: 5 -> 0", self.calls["notify"].call_args[0][0])

    def test_a_list_without_its_descriptions_stops(self):
        with mock.patch.object(Path, "write_text", autospec=True, side_effect=self.no_descriptions(Path.write_text)):
            self.start()
        self.assertIn("inat_field_descriptions", self.calls["notify"].call_args[0][0])
        self.assertEqual(len(counts.files(counts.STATES)), 1)

    @staticmethod
    def no_descriptions(write_text):
        return lambda path, *a, **k: None if "descriptions" in path.name else write_text(path, *a, **k)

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
        self.assertEqual(len(self.collected), 4)

    def test_a_count_is_never_overwritten(self):
        with contextlib.redirect_stdout(io.StringIO()):
            counts.write(counts.STATES, "2020-02-01", self.rows(counts.STATES, 5))
            with self.assertRaises(FileExistsError):
                counts.write(counts.STATES, "2020-02-01", self.rows(counts.STATES, 6))


if __name__ == "__main__":
    unittest.main()
