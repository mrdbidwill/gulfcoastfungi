"""Scan tubes, Verify strip and the MycoMap download (GCF_UPDATE_2026-12-06). Admin only.

Each scan is a POST, then a redirect, so reloading a page never records a scan twice. A refusal changes nothing. Every
change to a strip's tubes clears that strip's verified mark (Plate.unverify)."""

import csv
import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_POST

from audit.models import log

from . import codes
from .forms import ScanForm
from .manage_views import _admin, _set_status
from .models import STRIPS, Plate, Specimen, practice_mismatch

REFUSAL = "scan_refusal"


def find(code):
    if code.kind == codes.INAT:
        return Specimen.objects.select_related("plate").filter(inat_id=code.value).first()
    return Specimen.objects.select_related("plate").filter(slip_number=code.value).first()


def label(sp):
    """How a specimen is named on these screens: its slip number, else its iNaturalist number."""
    return sp.slip_number or (f"iNaturalist {sp.inat_id}" if sp.inat_id else f"Specimen #{sp.pk}")


def where(plate, pos):
    return f"strip {int(pos[1:])}, tube {plate.tube_in_strip(pos)} from the left"


def _refuse(request, text, add=None):
    request.session[REFUSAL] = {"text": f"{text} Nothing was changed.", "add": add}


def _filling(request, pk):
    _admin(request)
    plate = get_object_or_404(Plate, pk=pk)
    if plate.status != Plate.Status.FILLING:
        messages.error(
            request,
            f"Plate {plate} is {plate.get_status_display().lower()}: tubes can be scanned only "
            "while a plate is filling.",
        )
        return plate, redirect("plate_detail", plate.pk)
    return plate, None


def _rack(plate, by_pos, now=None, nxt=None):
    """The plate drawn as strips: one row per strip, tubes in fill order, left to right."""
    return [
        {
            "n": c,
            "verified": c in plate.verified_strips,
            "cells": [
                {
                    "pos": f"{r}{c}",
                    "sp": by_pos.get(f"{r}{c}"),
                    "skipped": f"{r}{c}" in plate.skipped,
                    "now": f"{r}{c}" == now,
                    "next": f"{r}{c}" == nxt,
                }
                for r in plate.rows
            ],
        }
        for c in STRIPS
    ]


@login_required
def scan(request, pk):
    plate, stop = _filling(request, pk)
    if stop:
        return stop
    form = ScanForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            done = _record(request, plate, form.cleaned_data["code"])
            if done:
                return redirect(f"{reverse('plate_scan', args=[plate.pk])}?{urlencode({'done': done})}")
        return redirect("plate_scan", plate.pk)
    by_pos = plate.by_position()
    nxt = plate.next_empty(by_pos)
    done = request.GET.get("done", "")
    now = by_pos.get(done)
    ctx = {
        "plate": plate,
        "form": ScanForm(),
        "nav": "manage",
        "refusal": request.session.pop(REFUSAL, None),
        "now": now,
        "now_pos": done if now else "",
        "now_where": where(plate, done) if now else "",
        "next": nxt,
        "next_where": where(plate, nxt) if nxt else "",
        "rack": _rack(plate, by_pos, done if now else None, nxt),
        "tubes": range(1, 9),
        "filled": len(by_pos),
        "can_undo": bool(plate.scan_trail),
    }
    return render(request, "manage/plate_scan.html", ctx)


def _record(request, plate, raw):
    """One scan: the specimen goes in the next empty tube, or the scan is refused. Returns the tube filled, or None."""
    code = codes.read(raw)
    if not code:
        _refuse(request, f"“{raw.strip()}” is not a slip number or an iNaturalist number.")
        return None
    with transaction.atomic():
        plate = Plate.objects.select_for_update().get(pk=plate.pk)
        sp = find(code)
        if not sp:
            add = (
                reverse("specimen_add")
                + "?"
                + urlencode(
                    {
                        "slip_number" if code.kind == codes.SLIP else "inat_id": code.value,
                        "practice": "1" if plate.practice else "",
                    }
                )
            )
            what = "slip number" if code.kind == codes.SLIP else "iNaturalist number"
            _refuse(request, f"No specimen with {what} {code.value} is entered.", add)
            return None
        if sp.plate_id and sp.position:
            _refuse(request, f"{label(sp)} is already in tube {sp.position} of plate {sp.plate}.")
            return None
        if sp.status != Specimen.Status.RECEIVED:
            _refuse(request, f"{label(sp)} is “{sp.get_status_display()}”; only “Specimen received” can go in a tube.")
            return None
        if sp.practice != plate.practice:
            _refuse(request, practice_mismatch(sp.practice))
            return None
        pos = plate.next_empty()
        if not pos:
            _refuse(request, "The plate is full: every tube is filled or left empty.")
            return None
        sp.plate, sp.position, sp.updated_by = plate, pos, request.user
        sp.save(update_fields=["plate", "position", "updated_by", "updated_at"])
        _set_status(sp, Specimen.Status.TUBED, request.user)
        plate.scan_trail = [*plate.scan_trail, ["fill", pos, sp.pk]]
        plate.save(update_fields=["scan_trail", "updated_at"])
        plate.unverify(pos)
        log(request, "plate.scan", plate, specimen=sp.pk, label=label(sp), position=pos)
    return pos


@login_required
@require_POST
def skip(request, pk):
    plate, stop = _filling(request, pk)
    if stop:
        return stop
    with transaction.atomic():
        plate = Plate.objects.select_for_update().get(pk=pk)
        pos = plate.next_empty()
        if not pos:
            _refuse(request, "The plate is full: every tube is filled or left empty.")
            return redirect("plate_scan", plate.pk)
        plate.skipped = [*plate.skipped, pos]
        plate.scan_trail = [*plate.scan_trail, ["skip", pos, None]]
        plate.save(update_fields=["skipped", "scan_trail", "updated_at"])
        plate.unverify(pos)
        log(request, "plate.skip", plate, position=pos)
    messages.success(request, f"Tube {pos} left empty.")
    return redirect("plate_scan", plate.pk)


@login_required
@require_POST
def undo(request, pk):
    plate, stop = _filling(request, pk)
    if stop:
        return stop
    with transaction.atomic():
        plate = Plate.objects.select_for_update().get(pk=pk)
        if not plate.scan_trail:
            _refuse(request, "There is nothing to undo on this plate.")
            return redirect("plate_scan", plate.pk)
        *rest, (kind, pos, sp_pk) = plate.scan_trail
        plate.scan_trail = rest
        if kind == "skip":
            plate.skipped = [p for p in plate.skipped if p != pos]
            plate.save(update_fields=["skipped", "scan_trail", "updated_at"])
            plate.unverify(pos)
            log(request, "plate.undo", plate, undone="skip", position=pos)
            messages.success(request, f"Undone: tube {pos} is no longer left empty.")
            return redirect("plate_scan", plate.pk)
        plate.save(update_fields=["scan_trail", "updated_at"])
        sp = Specimen.objects.filter(pk=sp_pk, plate=plate, position=pos, status=Specimen.Status.TUBED).first()
        if not sp:
            _refuse(request, f"Tube {pos} was changed after it was scanned, so it was not undone.")
            return redirect("plate_scan", plate.pk)
        sp.plate, sp.position, sp.updated_by = None, "", request.user
        sp.save(update_fields=["plate", "position", "updated_by", "updated_at"])
        _set_status(sp, Specimen.Status.RECEIVED, request.user)
        plate.unverify(pos)
        log(request, "plate.undo", plate, undone="fill", position=pos, specimen=sp.pk, label=label(sp))
    messages.success(request, f"Undone: {label(sp)} taken out of tube {pos}; back to “Specimen received”.")
    return redirect("plate_scan", plate.pk)


def _progress_key(plate, strip):
    return f"verify-{plate.pk}-{strip}"


@login_required
def verify(request, pk, strip):
    _admin(request)
    plate = get_object_or_404(Plate, pk=pk)
    if strip not in STRIPS:
        raise Http404
    expected = plate.strip_specimens(strip)
    key = _progress_key(plate, strip)
    ids = [s.pk for s in expected]
    progress = request.session.get(key)
    i = progress["i"] if progress and progress.get("ids") == ids else 0  # the strip changed: start again
    verified = strip in plate.verified_strips
    if request.method == "GET" and verified and not i and "again" not in request.GET:
        i = len(expected)  # verified and not being checked again: show it done
    if request.method == "POST":
        form = ScanForm(request.POST)
        if form.is_valid() and i < len(expected):
            i = _check(request, plate, strip, expected, i, form.cleaned_data["code"])
            request.session[key] = {"ids": ids, "i": i}
            if i == len(expected):
                request.session.pop(key, None)
        return redirect("plate_verify", plate.pk, strip)
    ctx = {
        "plate": plate,
        "strip": strip,
        "form": ScanForm(),
        "nav": "manage",
        "refusal": request.session.pop(REFUSAL, None),
        "verified": verified,
        "tubes": [
            {"pos": s.position, "sp": s, "n": plate.tube_in_strip(s.position), "done": k < i, "current": k == i}
            for k, s in enumerate(expected)
        ],
        "at": i,
        "total": len(expected),
        "want": expected[i] if i < len(expected) else None,
    }
    return render(request, "manage/plate_verify.html", ctx)


def _check(request, plate, strip, expected, i, raw):
    """One verify scan. A match moves on; a mismatch stops and does not advance. Returns the new position."""
    want = expected[i]
    code = codes.read(raw)
    got = find(code) if code else None
    if got and got.pk == want.pk:
        i += 1
        if i == len(expected):
            plate.verified_strips = sorted({*plate.verified_strips, strip})
            plate.save(update_fields=["verified_strips", "updated_at"])
            log(request, "plate.verify", plate, strip=strip, tubes=len(expected))
            messages.success(request, f"Strip {strip} is verified: all {len(expected)} tubes match.")
        return i
    scanned = code.value if code else raw.strip()
    if not got:
        there = "which is not entered as a specimen" if code else "which is not a slip number or an iNaturalist number"
    elif got.plate_id == plate.pk and got.position:
        there = f"which is in tube {got.position}"
    elif got.plate_id and got.position:
        there = f"which is in tube {got.position} of plate {got.plate}"
    else:
        there = "which is not in any tube"
    request.session[REFUSAL] = {
        "text": f"Tube {want.position} should hold {label(want)}; you scanned {scanned}, {there}. Check the bags and "
        "the tubes before going on.",
        "add": None,
    }
    return i


MYCOMAP_HEADER = ["Order", "Tube", "Voucher #", "Platform", "Observation Number"]


@login_required
def mycomap_csv(request, pk):
    """The plate for MycoMap's Pending Plates, in plate order. Order is the tube's place in that order (1 to 96)."""
    _admin(request)
    plate = get_object_or_404(Plate, pk=pk)
    by_pos = plate.by_position()
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", plate.name)
    filename = f"{'PRACTICE_' if plate.practice else ''}{name}_for_MycoMap.csv"
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    out = csv.writer(response)
    out.writerow(MYCOMAP_HEADER)
    for n, pos in enumerate(plate.order(), 1):
        sp = by_pos.get(pos)
        if sp:
            mycomap_tube = f"{pos[0]}{int(pos[1:]):02d}"
            out.writerow([n, mycomap_tube, sp.slip_number, "iNaturalist" if sp.inat_id else "", sp.inat_id or ""])
    return response
