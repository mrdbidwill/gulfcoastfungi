"""The public Guides pages (the app and its models keep the name Tool, docs/DECISIONS.md 2026-12-24). Nothing shows,
and the section is not in the menu, until a guide has a published version."""

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from .models import Image, Tool

# How big gcf.css shows a photo on a desktop screen: the page's text column, the photo grid's narrowest column and gap,
# and the largest a photo is drawn (.wrap, main, .photos and .photos img in static/gcf.css).
COLUMN, GRID_MIN, GRID_GAP, MAX_WIDE, MAX_HIGH = 1004, 260, 14, 640, 560


def mark_enlargeable(photos):
    """Sets p.enlarges on each photo of one group: true when the file is at least a fifth larger than the page draws it,
    so that clicking it shows more."""
    photos = list(photos)
    columns = max(1, min(len(photos), (COLUMN + GRID_GAP) // (GRID_MIN + GRID_GAP)))
    cell = (COLUMN - GRID_GAP * (columns - 1)) / columns
    for p in photos:
        wide, high = p.image.width, p.image.height
        drawn = min(wide, cell, MAX_WIDE, wide * MAX_HIGH / high)
        p.enlarges = wide > 1.2 * drawn
    return photos


def _page(request, tool, version, **extra):
    contents = version.contents()
    contents["top_photos"] = mark_enlargeable(contents["top_photos"])
    groups = [contents["top_photos"]]
    for key in ("videos", "steps", "before", "after"):
        groups += [mark_enlargeable(item.photos.all()) for item in contents[key]]
    parts = contents["parts"]
    context = {
        "title": tool.name,
        "description": version.tagline or f"{tool.name}, a guide by {tool.creator_name}.",
        "nav": "tools",
        "tool": tool,
        "may_edit": tool.editable_by(request.user),
        "version": version,
        "history": tool.published,
        # Columns of the parts table no part uses are left out
        "part_columns": {
            "quantity": any(p.quantity for p in parts),
            "source": any(p.source or p.source_url for p in parts),
            "comment": any(p.comment for p in parts),
        },
        "photos_enlarge": any(p.enlarges for group in groups for p in group),
        **contents,
        **extra,
    }
    return render(request, "builds/detail.html", context)


@require_safe
def tool_list(request):
    tools = [{"tool": t, "version": t.current} for t in Tool.objects.public()]
    if not tools:
        raise Http404
    description = "Guides to collecting, preparing and DNA sequencing fungi, and to the tools for it, with parts, steps and photos from the people who made them."
    return render(
        request, "builds/list.html", {"title": "Guides", "description": description, "nav": "tools", "tools": tools}
    )


@require_safe
def tool_detail(request, slug):
    tool = get_object_or_404(Tool.objects.public(), slug=slug)
    return _page(request, tool, tool.current)


@require_safe
def tool_version(request, slug, number):
    tool = get_object_or_404(Tool.objects.public(), slug=slug)
    version = get_object_or_404(tool.published, number=number)
    current = tool.current
    return _page(request, tool, version, older=version != current, noindex=True)


@require_safe
def tool_preview(request, token):
    """The draft (or, without one, the newest version) for anyone its creator gives the link to."""
    tool = get_object_or_404(Tool, preview_token=token, hidden=False)
    version = tool.open_version or tool.current
    if version is None:
        raise Http404
    response = _page(request, tool, version, preview=True)
    response["Referrer-Policy"] = "no-referrer"
    return response


@require_safe
def photo(request, name):
    """A hidden guide's photos show only to signed-in creators and Admins, for their editing pages."""
    image = Image.objects.filter(name=name, photos__version__tool__hidden=False).first()
    if image is None and request.user.is_authenticated and request.user.can_make_tools:
        image = Image.objects.filter(name=name).first()
    if image is None:
        raise Http404
    response = HttpResponse(bytes(image.data), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=86400"
    return response
