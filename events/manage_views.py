"""Signed-in screens: Event planners manage their group's events; Admins manage every group's."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from audit.models import log

from .forms import POSTING_RULE, EventForm
from .models import Event


def _visible(user):
    qs = Event.objects.select_related("group")
    return qs if user.is_admin else qs.filter(group__in=user.planner_groups())


def _check(user, event):
    if not user.can_manage_group(event.group):
        raise PermissionDenied


@login_required
def dashboard(request):
    u = request.user
    if not (u.is_admin or u.planner_groups().exists()):
        if u.tool_creator:
            return redirect("manage_tools")
        return render(request, "manage/no_role.html")
    tab = request.GET.get("tab", "upcoming")
    qs = _visible(u)
    if tab == "deleted":
        events = qs.filter(deleted_at__isnull=False)
    elif tab == "pending":
        events = qs.live().upcoming().filter(published=False)
    elif tab == "past":
        events = qs.live().past().order_by("-starts_at")
    else:
        events = qs.live().upcoming()
    groups = None if u.is_admin else u.planner_groups()
    pending = qs.live().upcoming().filter(published=False).count() if u.is_admin else 0
    return render(
        request,
        "manage/events.html",
        {"events": events, "tab": tab, "groups": groups, "pending": pending, "nav": "manage"},
    )


@login_required
def event_add(request):
    u = request.user
    if not (u.is_admin or u.planner_groups().exists()):
        raise PermissionDenied
    form = EventForm(request.POST or None, user=u)
    if request.method == "POST" and form.is_valid():
        ev = form.save(commit=False)
        _check(u, ev)
        ev.created_by = ev.updated_by = u
        ev.save()
        log(request, "event.create", ev, after=ev.snapshot())
        if not ev.group.trusted and not u.is_admin:
            messages.success(
                request,
                f'Saved: "{ev.title}". It is held for review and will appear on the Events page once an admin publishes it, usually within a day.',
            )
        else:
            messages.success(request, f'Saved: "{ev.title}".')
        return redirect("manage_events")
    return render(request, "manage/event_form.html", {"form": form, "nav": "manage", "rule": POSTING_RULE})


@login_required
def event_edit(request, pk):
    ev = get_object_or_404(Event.objects.live(), pk=pk)
    _check(request.user, ev)
    before = ev.snapshot()
    form = EventForm(request.POST or None, instance=ev, user=request.user)
    if request.method == "POST" and form.is_valid():
        ev = form.save(commit=False)
        _check(request.user, ev)
        ev.updated_by = request.user
        ev.save()
        after = ev.snapshot()
        changed = {k: [before[k], after[k]] for k in after if before[k] != after[k]}
        log(request, "event.update", ev, changed=changed)
        messages.success(request, f'Saved: "{ev.title}".')
        return redirect("manage_events")
    return render(request, "manage/event_form.html", {"form": form, "event": ev, "nav": "manage", "rule": POSTING_RULE})


@login_required
def event_delete(request, pk):
    ev = get_object_or_404(Event.objects.live(), pk=pk)
    _check(request.user, ev)
    if request.method == "POST":
        ev.deleted_at, ev.deleted_by = timezone.now(), request.user
        ev.save(update_fields=["deleted_at", "deleted_by"])
        log(request, "event.delete", ev, before=ev.snapshot())
        messages.success(request, f'Deleted: "{ev.title}". An admin can restore it for 90 days.')
        return redirect("manage_events")
    return render(request, "manage/event_delete.html", {"event": ev, "nav": "manage"})


@login_required
@require_POST
def event_restore(request, pk):
    if not request.user.is_admin:
        raise PermissionDenied
    ev = get_object_or_404(Event, pk=pk, deleted_at__isnull=False)
    ev.deleted_at = ev.deleted_by = None
    ev.save(update_fields=["deleted_at", "deleted_by"])
    log(request, "event.restore", ev)
    messages.success(request, f'Restored: "{ev.title}".')
    return redirect("/manage/?tab=deleted")
