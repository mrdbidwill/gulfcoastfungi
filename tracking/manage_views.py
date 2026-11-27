"""Admin-only screens: specimens and plates. Every change is audited; every status change is kept for the public timeline."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from audit.models import log

from .forms import PlateForm, SpecimenForm
from .models import Plate, Specimen, StatusChange

ROWS = "ABCDEFGH"


def _admin(request):
    if not request.user.is_admin:
        raise PermissionDenied


def _set_status(sp, status, user):
    if sp.status != status or not sp.history.exists():
        sp.status = status
        sp.status_changed_at = timezone.now()
        sp.save(update_fields=["status", "status_changed_at", "updated_at"])
        StatusChange.objects.create(specimen=sp, status=status, by=user)


@login_required
def specimens(request):
    _admin(request)
    tab = request.GET.get("tab", "open")
    q = request.GET.get("q", "").strip()
    qs = Specimen.objects.select_related("plate")
    if tab == "open":
        qs = qs.exclude(
            status__in=[
                Specimen.Status.POSTED,
                Specimen.Status.NO_RESULT,
                Specimen.Status.WITHDRAWN,
                Specimen.Status.DECLINED,
            ]
        )
    elif tab in Specimen.Status.values:
        qs = qs.filter(status=tab)
    if q:
        cond = Q(submitter_name__icontains=q) | Q(submitter_email__icontains=q) | Q(plate__name__icontains=q)
        if q.isdigit():
            cond |= Q(inat_id=int(q))
        qs = qs.filter(cond)
    counts = dict(Specimen.objects.values_list("status").annotate(n=Count("pk")))
    return render(
        request,
        "manage/specimens.html",
        {"specimens": qs, "tab": tab, "q": q, "nav": "manage", "statuses": Specimen.Status.choices, "counts": counts},
    )


@login_required
def specimen_add(request):
    _admin(request)
    initial = {"plate": request.GET.get("plate"), "position": request.GET.get("position", "")}
    form = SpecimenForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            sp = form.save(commit=False)
            sp.created_by = sp.updated_by = request.user
            sp.status_changed_at = timezone.now()
            sp.save()
            StatusChange.objects.create(specimen=sp, status=sp.status, by=request.user)
            log(request, "specimen.create", sp, after=sp.snapshot())
        messages.success(request, f"Saved: {sp}.")
        return redirect("specimens")
    return render(request, "manage/specimen_form.html", {"form": form, "nav": "manage"})


@login_required
def specimen_edit(request, pk):
    _admin(request)
    sp = get_object_or_404(Specimen, pk=pk)
    before, old_status = sp.snapshot(), sp.status
    form = SpecimenForm(request.POST or None, instance=sp)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            sp = form.save(commit=False)
            sp.updated_by = request.user
            if sp.status != old_status:
                sp.status_changed_at = timezone.now()
            sp.save()
            if sp.status != old_status:
                StatusChange.objects.create(specimen=sp, status=sp.status, by=request.user)
            after = sp.snapshot()
            log(
                request,
                "specimen.update",
                sp,
                changed={k: [before[k], after[k]] for k in after if before[k] != after[k]},
            )
        messages.success(request, f"Saved: {sp}.")
        nxt = request.GET.get("next", "")
        if url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
            return redirect(nxt)
        return redirect("specimens")
    return render(
        request,
        "manage/specimen_form.html",
        {"form": form, "specimen": sp, "nav": "manage", "history": sp.history.select_related("by")},
    )


@login_required
def plates(request):
    _admin(request)
    qs = Plate.objects.annotate(n=Count("specimens"))
    return render(request, "manage/plates.html", {"plates": qs, "nav": "manage"})


@login_required
def plate_add(request):
    _admin(request)
    form = PlateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        t = form.save()
        log(request, "plate.create", t, after=t.snapshot())
        messages.success(request, f"Saved plate {t}.")
        return redirect("plate_detail", t.pk)
    return render(request, "manage/plate_form.html", {"form": form, "nav": "manage"})


@login_required
def plate_edit(request, pk):
    _admin(request)
    t = get_object_or_404(Plate, pk=pk)
    before = t.snapshot()
    form = PlateForm(request.POST or None, instance=t)
    if request.method == "POST" and form.is_valid():
        t = form.save()
        after = t.snapshot()
        log(request, "plate.update", t, changed={k: [before[k], after[k]] for k in after if before[k] != after[k]})
        messages.success(request, f"Saved plate {t}.")
        return redirect("plate_detail", t.pk)
    return render(request, "manage/plate_form.html", {"form": form, "plate": t, "nav": "manage"})


@login_required
def plate_detail(request, pk):
    _admin(request)
    t = get_object_or_404(Plate, pk=pk)
    by_pos = {s.position: s for s in t.specimens.all() if s.position}
    grid = [{"row": r, "cells": [{"pos": f"{r}{c}", "sp": by_pos.get(f"{r}{c}")} for c in range(1, 13)]} for r in ROWS]
    return render(
        request,
        "manage/plate_detail.html",
        {
            "plate": t,
            "grid": grid,
            "nav": "manage",
            "cols": range(1, 13),
            "unplaced": t.specimens.filter(position=""),
            "filled": len(by_pos),
        },
    )


@login_required
@require_POST
def plate_ship(request, pk):
    _admin(request)
    t = get_object_or_404(Plate, pk=pk)
    with transaction.atomic():
        t.status, t.shipped_on = Plate.Status.SHIPPED, t.shipped_on or timezone.localdate()
        t.save()
        moved = 0
        for sp in t.specimens.filter(status=Specimen.Status.TUBED):
            _set_status(sp, Specimen.Status.SHIPPED, request.user)
            moved += 1
        log(request, "plate.ship", t, after=t.snapshot(), specimens=moved)
    messages.success(request, f'Plate {t} marked shipped; {moved} specimen(s) now show "Shipped to the lab".')
    return redirect("plate_detail", t.pk)
