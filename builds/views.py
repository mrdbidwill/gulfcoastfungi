"""The public Tools pages. Nothing shows, and the section is not in the menu, until a tool has a published version."""

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from .models import Image, Tool


def _page(request, tool, version, **extra):
    contents = version.contents()
    parts = contents["parts"]
    threads = []  # a question with its answers; an entry without a question is one more answer to the one above
    for q in contents["questions"]:
        if q.question or not threads:
            threads.append([])
        threads[-1].append(q)
    context = {
        "title": tool.name,
        "description": version.tagline or f"{tool.name}, a tool by {tool.creator_name}.",
        "nav": "tools",
        "tool": tool,
        "version": version,
        "history": tool.published,
        # Columns of the parts table no part uses are left out
        "part_columns": {
            "quantity": any(p.quantity for p in parts),
            "source": any(p.source or p.source_url for p in parts),
            "comment": any(p.comment for p in parts),
        },
        "threads": threads,
        **contents,
        **extra,
    }
    return render(request, "builds/detail.html", context)


@require_safe
def tool_list(request):
    tools = [{"tool": t, "version": t.current} for t in Tool.objects.public()]
    if not tools:
        raise Http404
    description = "Tools for collecting, preparing and DNA sequencing fungi, with parts, steps and photos from the people who made them."
    return render(
        request, "builds/list.html", {"title": "Tools", "description": description, "nav": "tools", "tools": tools}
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
    """A hidden tool's photos show only to signed-in creators and Admins, for their editing pages."""
    image = Image.objects.filter(name=name, photos__version__tool__hidden=False).first()
    if image is None and request.user.is_authenticated and request.user.can_make_tools:
        image = Image.objects.filter(name=name).first()
    if image is None:
        raise Http404
    response = HttpResponse(bytes(image.data), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=86400"
    return response
