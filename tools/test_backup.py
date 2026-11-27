"""Tests for deploy/prune_backups.sh (the cleanup step of deploy/backup.sh). Run with the tools tests:
python3 -m unittest discover -s tools -t ."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

BASH = shutil.which("bash")
SCRIPT = Path(__file__).resolve().parent.parent / "deploy" / "prune_backups.sh"


def run(folder):
    # Our own script on a temporary folder: no outside input.
    return subprocess.run([BASH, str(SCRIPT), str(folder)], capture_output=True, text=True, check=False)  # noqa: S603


class Prune(unittest.TestCase):
    def test_empty_folder_is_not_an_error(self):
        """Before the first monthly dump exists the cleanup must still succeed, so backup.sh goes on to clearsessions."""
        with tempfile.TemporaryDirectory() as d:
            r = run(d)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_dailies_only_no_monthly_yet(self):
        with tempfile.TemporaryDirectory() as d:
            for day in range(1, 4):
                (Path(d) / f"daily_2026-11-{day:02d}.dump").write_bytes(b"PGDMP")
            r = run(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(list(Path(d).glob("daily_*.dump"))), 3)

    def test_keeps_newest_14_daily_and_6_monthly(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for day in range(1, 21):
                (folder / f"daily_2026-11-{day:02d}.dump").write_bytes(b"PGDMP")
            for month in range(1, 10):
                (folder / f"monthly_2026-{month:02d}.dump").write_bytes(b"PGDMP")
            (folder / "backup.log").write_text("kept")
            r = run(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            dailies = sorted(p.name for p in folder.glob("daily_*.dump"))
            monthlies = sorted(p.name for p in folder.glob("monthly_*.dump"))
            self.assertEqual(dailies[0], "daily_2026-11-07.dump")
            self.assertEqual(len(dailies), 14)
            self.assertEqual(monthlies, [f"monthly_2026-{m:02d}.dump" for m in range(4, 10)])
            self.assertTrue((folder / "backup.log").exists())
