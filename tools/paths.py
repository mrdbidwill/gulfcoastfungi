"""Folders the data tools write to."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
HELD = DATA / "held"  # kept on the Mac, not in git (DATA_LICENSE.md)
