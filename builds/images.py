"""Uploaded photos: checked, turned upright, resized and saved as a new JPEG, which leaves out everything the camera
hid in the file (place, date, device)."""

import io

from PIL import Image as Pillow
from PIL import ImageOps

from .models import Image

MAX_BYTES = 10_000_000
MAX_PIXELS = 60_000_000
MAX_SIDE = 1600
FORMATS = ("JPEG", "PNG", "WEBP")


class BadPhoto(ValueError):
    """Not a photo this site can use; the message is for the person who sent it."""


def store(upload):
    if upload.size > MAX_BYTES:
        raise BadPhoto("That photo is over 10 MB. Save a smaller copy and try again.")
    try:
        with Pillow.open(upload, formats=FORMATS) as opened:
            if opened.width * opened.height > MAX_PIXELS:
                raise BadPhoto("That photo has too many pixels. Save a smaller copy and try again.")
            photo = ImageOps.exif_transpose(opened).convert("RGBA")
    except BadPhoto:
        raise
    except (OSError, SyntaxError, ValueError, Pillow.DecompressionBombError) as e:
        raise BadPhoto("That file could not be read as a JPEG, PNG or WebP photo.") from e
    photo.thumbnail((MAX_SIDE, MAX_SIDE))
    flat = Pillow.new("RGB", photo.size, "white")
    flat.paste(photo, mask=photo)
    out = io.BytesIO()
    flat.save(out, "JPEG", quality=85, optimize=True)
    return Image.objects.create(width=flat.width, height=flat.height, data=out.getvalue())
