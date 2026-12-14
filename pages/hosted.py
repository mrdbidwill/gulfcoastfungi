"""Pages kept on gulfcoastfungi.com for somebody else, exactly as they sent them.

Brian Hunt's Lumen Granuli Praecisi (v1.0), hosted here since 2026-11-23 (PLAN.md; Will, 2026-11-11: keep it working
in both places). The files in hosted/ are byte-for-byte the author's. As the page is served, the shared disclaimer
(Claude_AI/shared_reference/disclaimer/) is added at the bottom of its body; the author's file is not edited.

The author's files are not in the public repository until Will confirms the author's terms allow it (DATA_LICENSE.md);
hosted/ is kept on the Mac and deployed from there. Without it these addresses answer 404.
"""

import base64
import hashlib
import mimetypes
import re

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.utils.csp import CSP
from django.views.decorators.http import require_safe

HOSTED_DIR = settings.BASE_DIR / "hosted"
PAGES = {
    "lumen-granuli-praecisi": {"folder": "lumen_granuli_praecisi_v1_0", "page": "index.html"},
}
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*\.(jpe?g|png|gif|webp)$", re.IGNORECASE)
BODY_CLOSE = re.compile(rb"</body\s*>", re.IGNORECASE)
STYLE_BLOCK = re.compile(rb"<style[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)


def available(slug):
    page = PAGES.get(slug)
    return page is not None and (HOSTED_DIR / page["folder"] / page["page"]).is_file()


def _style_hashes(body):
    """CSP hashes of the author's own <style> blocks, so they work without allowing inline styles anywhere else."""
    return [
        "'sha256-" + base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode() + "'"
        for m in STYLE_BLOCK.finditer(body)
    ]


def _with_disclaimer(body):
    notice = (
        f'<link rel="stylesheet" href="{static("hosted.css")}">'.encode()
        + render_to_string("_disclaimer.html").strip().encode()
    )
    ends = list(BODY_CLOSE.finditer(body))
    if ends:
        return body[: ends[-1].start()] + notice + body[ends[-1].start() :]
    return body + notice


@require_safe
def page(request, slug):
    if not available(slug):
        raise Http404
    p = PAGES[slug]
    body = (HOSTED_DIR / p["folder"] / p["page"]).read_bytes()
    response = HttpResponse(_with_disclaimer(body), content_type="text/html; charset=utf-8")
    # The same policy as every page, plus the author's <style> blocks by hash (what @csp_override sets).
    response._csp_config = {**settings.SECURE_CSP, "style-src": [CSP.SELF, *_style_hashes(body)]}
    # The page is served as its author sent it, so its official address goes in a header, not a <link> tag
    # (Google Search Console, 2026-12-13: "Duplicate without user-selected canonical").
    response["Link"] = f'<{settings.SITE_URL}{request.path}>; rel="canonical"'
    return response


@require_safe
def image(request, slug, name):
    if not available(slug) or not SAFE_NAME.match(name):
        raise Http404
    path = HOSTED_DIR / PAGES[slug]["folder"] / "images_web" / name
    if not path.is_file():
        raise Http404
    resp = FileResponse(path.open("rb"), content_type=mimetypes.guess_type(name)[0] or "application/octet-stream")
    resp["Cache-Control"] = "public, max-age=86400"
    return resp
