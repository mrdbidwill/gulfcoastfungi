"""Signed-in screens for Guides (the model is Tool): creators edit their own, Admins every one. Only a draft can be edited. A new
version from a creator who is not trusted waits for an Admin; so does one with words the site's rules may forbid."""

import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMessage
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from audit.models import log

from .forms import FORMS, ProblemForm, ToolForm, VersionForm
from .models import KINDS, Photo, ProblemReport, Tool, Version, delete_unused_images

State = Version.State
logger = logging.getLogger(__name__)


def _allowed(user, tool):
    if not tool.editable_by(user):
        raise PermissionDenied


def _editable(user, version):
    return version.state == State.DRAFT or (version.state == State.SUBMITTED and user.is_admin)


def _open(request, pk):
    """The version, if this user may change it now. Locked until the view's transaction ends, so that it cannot be
    published, sent for review or deleted halfway through a change."""
    version = get_object_or_404(Version.objects.select_for_update(of=("self",)).select_related("tool"), pk=pk)
    _allowed(request.user, version.tool)
    if not _editable(request.user, version):
        raise PermissionDenied
    return version


def _item(request, kind, pk):
    if kind not in KINDS:
        raise Http404
    items = KINDS[kind].objects
    version = _open(request, get_object_or_404(items.values_list("version_id", flat=True), pk=pk))
    item = get_object_or_404(items, pk=pk)  # read again now that nobody else can change it
    item.version = version
    return item


def _may_rename(user, tool):
    """A new name shows at once, so a creator whose versions are reviewed cannot change it after the first is
    published, and no creator can while a version waits for review."""
    if user.is_admin:
        return True
    waiting = tool.versions.filter(state=State.SUBMITTED).exists()
    return not waiting and (user.tool_trusted or not tool.published.exists())


def _back(tool, anchor=""):
    return redirect(reverse("tool_work", args=[tool.pk]) + (f"#{anchor}" if anchor else ""))


@login_required
def tools(request):
    u = request.user
    if not u.can_make_tools:
        raise PermissionDenied
    mine = Tool.objects.select_related("owner")
    mine = mine if u.is_admin else mine.filter(owner=u)
    rows = [{"tool": t, "current": t.current, "open": t.open_version} for t in mine]
    reports = ProblemReport.objects.filter(done=False).select_related("reporter") if u.is_admin else []
    return render(request, "manage/tools.html", {"rows": rows, "reports": reports, "nav": "manage"})


@login_required
def problem_report(request):
    """Saved first, then emailed to the site's address, so a report survives a mail failure."""
    if not request.user.can_make_tools:
        raise PermissionDenied
    page = request.GET.get("page", "")[:200]
    if not page.startswith("/manage/"):  # an admin gets it as a link, so only this section's own pages
        page = ""
    browser = request.META.get("HTTP_USER_AGENT", "")[:300]
    report = ProblemReport(reporter=request.user, page=page, browser=browser)
    form = ProblemForm(request.POST or None, instance=report)
    if request.method == "POST" and form.is_valid():
        form.save()
        where = request.build_absolute_uri(reverse("manage_tools"))
        body = (
            f"From: {request.user} ({request.user.email})\nPage: {page}\nBrowser: {browser}\n\n{report.text}\n\n{where}"
        )
        mail = EmailMessage(
            "[Gulf Coast Fungi] A guide creator reports a problem",
            body,
            to=[settings.CONTACT_EMAIL],
            reply_to=[request.user.email],
        )
        try:
            mail.send()
        except OSError:  # includes every smtplib error; the report is saved and shows in Manage, Guides
            logger.warning("problem report %s was saved but not emailed", report.pk)
        messages.success(request, "Thank you. Your report was sent, and you will get an answer by email.")
        return redirect("manage_tools")
    context = {"form": form, "heading": "Report a problem", "reporting": True, "nav": "manage"}
    return render(request, "manage/tool_form.html", context)


@login_required
@require_POST
def problem_done(request, pk):
    if not request.user.is_admin:
        raise PermissionDenied
    report = get_object_or_404(ProblemReport, pk=pk)
    report.done = True
    report.save(update_fields=["done"])
    log(request, "tool.problem_done", report)
    return redirect("manage_tools")


@login_required
def tool_add(request):
    if not request.user.can_make_tools:
        raise PermissionDenied
    form = ToolForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            tool = form.save()
            Version.objects.create(tool=tool, license=Version.License.CC_BY)
        log(request, "tool.create", tool)
        return _back(tool)
    return render(request, "manage/tool_form.html", {"form": form, "heading": "Add a guide", "nav": "manage"})


@login_required
@transaction.atomic
def tool_edit(request, pk):
    tool = get_object_or_404(Tool.objects.select_for_update(), pk=pk)
    _allowed(request.user, tool)
    if not _may_rename(request.user, tool):
        raise PermissionDenied
    form = ToolForm(request.POST or None, instance=tool, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        log(request, "tool.update", tool, changed=form.changed_data)
        messages.success(request, "Saved.")
        return _back(tool)
    return render(
        request,
        "manage/tool_form.html",
        {"form": form, "heading": f"Name and settings: {tool}", "tool": tool, "nav": "manage"},
    )


@login_required
def tool_work(request, pk):
    """One guide: its open version with everything in it, and its history."""
    tool = get_object_or_404(Tool.objects.select_related("owner"), pk=pk)
    _allowed(request.user, tool)
    u, version = request.user, tool.open_version
    context = {
        "tool": tool,
        "version": version,
        "history": tool.published,
        "may_rename": _may_rename(u, tool),
        "preview_url": request.build_absolute_uri(reverse("tool_preview", args=[tool.preview_token])),
        "nav": "manage",
    }
    if version:
        flagged = version.flagged_words()
        context |= {
            "editable": _editable(u, version),
            "stamp": version.stamp(),
            "problems": version.problems(),
            "flagged": flagged,
            "publishes": u.is_admin or (u.tool_trusted and not flagged),
            **version.contents(),
        }
    return render(request, "manage/tool_work.html", context)


@login_required
@require_POST
def preview_renew(request, pk):
    tool = get_object_or_404(Tool, pk=pk)
    _allowed(request.user, tool)
    tool.renew_preview()
    log(request, "tool.preview_renew", tool)
    messages.success(request, "Made a new private link. The old one no longer works.")
    return _back(tool)


@login_required
@transaction.atomic
def version_edit(request, pk):
    version = _open(request, pk)
    form = VersionForm(request.POST or None, instance=version)
    if request.method == "POST" and form.is_valid():
        form.save()
        log(request, "tool.version_edit", version, changed=form.changed_data)
        return _back(version.tool)
    return render(
        request,
        "manage/tool_form.html",
        {"form": form, "heading": f"Introduction and license: {version}", "tool": version.tool, "nav": "manage"},
    )


@login_required
@require_POST
def version_new(request, pk):
    """A new draft that starts as a copy of a published version, the newest or an older one."""
    source = get_object_or_404(Version, pk=pk, state=State.PUBLISHED)
    _allowed(request.user, source.tool)
    with transaction.atomic():
        tool = Tool.objects.select_for_update().get(pk=source.tool_id)
        if tool.open_version:
            messages.error(request, "Finish or delete the open version first.")
            return _back(tool)
        taken = set(tool.versions.values_list("number", flat=True))
        major, n = tool.current.number.split(".")[0], 1
        while f"{major}.{n}" in taken:
            n += 1
        draft = source.copy_to_draft(f"{major}.{n}")
    log(request, "tool.version_new", draft, copied_from=source.number)
    messages.success(request, f"Version {draft.number} started as a copy of {source.number}. Only you can see it.")
    return _back(tool)


@login_required
@transaction.atomic
def version_discard(request, pk):
    version = _open(request, pk)
    tool, number = version.tool, version.number
    only = not tool.published.exists()
    if request.method == "POST":
        log(request, "tool.version_discard", version)
        version.delete()
        if only:
            tool.delete()
        delete_unused_images()
        messages.success(request, f"Deleted {tool.name}." if only else f"Deleted the unpublished version {number}.")
        return redirect("manage_tools")
    what = f"{tool.name} and everything in it" if only else f"unpublished version {number}"
    return render(request, "manage/tool_delete.html", {"tool": tool, "what": what, "only": only, "nav": "manage"})


@login_required
@require_POST
def version_action(request, pk, action):
    """submit, withdraw, return (with a note) or publish."""
    with transaction.atomic():
        rows = Version.objects.select_for_update(of=("self", "tool")).select_related("tool")
        version = get_object_or_404(rows, pk=pk)
        _allowed(request.user, version.tool)
        u, tool = request.user, version.tool
        if action in ("submit", "publish") and (found := version.problems()):
            messages.error(request, " ".join(found))
            return _back(tool)
        if action == "publish" and _editable(u, version):
            if not (u.is_admin or (u.tool_trusted and not version.flagged_words())):
                raise PermissionDenied
            if request.POST.get("stamp") != version.stamp():
                messages.error(
                    request, "Not published: something changed after you opened the page. Look it over again."
                )
                return _back(tool)
            tool.renew_preview()  # whoever had the link to this draft does not see the next one
            version.state, version.review_note = State.PUBLISHED, ""
            version.published_at, version.published_by = timezone.now(), u
            done = f"Published version {version.number}."
        elif action == "submit" and version.state == State.DRAFT:
            version.state, version.review_note = State.SUBMITTED, ""
            done = "Sent for review. An admin will publish it or send it back with a note."
        elif action == "withdraw" and version.state == State.SUBMITTED:
            version.state = State.DRAFT
            done = "Back to a draft; you can edit it again."
        elif action == "return" and version.state == State.SUBMITTED and u.is_admin:
            version.state, version.review_note = State.DRAFT, request.POST.get("note", "").strip()[:1000]
            done = "Sent back to its creator."
        else:
            raise PermissionDenied
        version.save()
    log(request, f"tool.version_{action}", version)
    messages.success(request, done)
    return _back(tool)


def _form_page(request, form, version, kind, item=None):
    heading = f"Edit {kind}: {item}" if item else f"Add a {kind}"
    context = {"form": form, "heading": heading, "tool": version.tool, "kind": kind, "item": item, "nav": "manage"}
    return render(request, "manage/tool_form.html", context)


@login_required
@transaction.atomic
def item_add(request, pk, kind):
    version = _open(request, pk)
    if kind not in KINDS:
        raise Http404
    extra = {"goes_with": request.GET.get("with", "")} if kind == "photo" else {}
    form = FORMS[kind](request.POST or None, request.FILES or None, instance=KINDS[kind](version=version), **extra)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        others = [str(pk) for pk in item.siblings().exclude(pk=item.pk).values_list("pk", flat=True)]
        after = request.GET.get("after", "")
        item.place(others.index(after) + 1 if after in others else len(others))
        log(request, "tool.item_add", version, kind=kind, item=str(item))
        return _back(version.tool, _anchor(kind, item))
    return _form_page(request, form, version, kind)


@login_required
@transaction.atomic
def item_edit(request, kind, pk):
    item = _item(request, kind, pk)
    place = [getattr(item, f) for f in item.GROUP]
    form = FORMS[kind](request.POST or None, request.FILES or None, instance=item)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        if place != [getattr(item, f) for f in item.GROUP]:
            item.place(item.siblings().count())  # moved to another list: last there
        delete_unused_images()
        log(request, "tool.item_edit", item.version, kind=kind, item=str(item), changed=form.changed_data)
        return _back(item.version.tool, _anchor(kind, item))
    return _form_page(request, form, item.version, kind, item)


@login_required
@transaction.atomic
def item_delete(request, kind, pk):
    item = _item(request, kind, pk)
    version = item.version
    if request.method == "POST":
        log(request, "tool.item_delete", version, kind=kind, item=str(item))
        item.delete()
        delete_unused_images()
        return _back(version.tool, f"{kind}s")
    has_photos = kind in Photo.PARENTS and item.photos.exists()
    context = {"tool": version.tool, "what": f"{kind} “{item}”", "has_photos": has_photos, "nav": "manage"}
    return render(request, "manage/tool_delete.html", context)


@login_required
@require_POST
@transaction.atomic
def item_move(request, kind, pk):
    item = _item(request, kind, pk)
    step = {"up": -1, "down": 1}.get(request.POST.get("direction"))
    if step is None:
        raise Http404
    item.place(item.index() + step)
    log(request, "tool.item_move", item.version, kind=kind, item=str(item), direction=request.POST["direction"])
    return _back(item.version.tool, _anchor(kind, item))


def _anchor(kind, item):
    if kind == "photo":
        kind, item = next(((p, v) for p in Photo.PARENTS if (v := getattr(item, p))), (kind, item))
    return f"{kind}-{item.pk}"
