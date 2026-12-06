"""The one code reader (GCF_UPDATE_2026-12-06): what a scanner or a person typed, read as an iNaturalist observation
number or a field slip number, or nothing.

A Tera D5300 types the code, then Enter. MycoMap's field data slips carry a QR code with the bare slip number
(AL26-00018); Alan Rockefeller's dikarya.us labels carry the observation link."""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

INAT = "inat"
SLIP = "slip"

DIGITS = re.compile(r"[0-9]{5,15}", re.ASCII)
INAT_HOST = re.compile(r"(?:[a-z0-9-]+\.)*inaturalist\.[a-z]{2,}(?:\.[a-z]{2,})?", re.ASCII)
INAT_PATH = re.compile(r"/observations/([0-9]{1,15})/?", re.ASCII)
SLIP_RE = re.compile(r"[A-Z0-9]+(?:-[A-Z0-9]+){1,3}", re.ASCII)
SLIP_MAX = 30


@dataclass(frozen=True)
class Code:
    kind: str
    value: int | str

    def __str__(self):
        return str(self.value)


def read(raw):
    """A Code for an iNaturalist number or a slip number, or None."""
    text = (raw or "").strip()
    if not text:
        return None
    if DIGITS.fullmatch(text):
        return Code(INAT, int(text))
    number = _inat_link(text)
    if number is not None:
        return Code(INAT, number)
    slip = text.upper()
    if len(slip) <= SLIP_MAX and SLIP_RE.fullmatch(slip) and any(c.isdigit() for c in slip):
        return Code(SLIP, slip)
    return None


def _inat_link(text):
    if "://" not in text:
        text = "https://" + text
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not INAT_HOST.fullmatch(parts.hostname or ""):
        return None
    m = INAT_PATH.fullmatch(parts.path)
    return int(m.group(1)) if m else None
