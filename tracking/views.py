"""Public status lookup (no account): shows the steps a specimen has reached. Never the submitter's name or email."""

from django.shortcuts import render

from . import codes
from .forms import LookupForm
from .models import Specimen

# Shown publicly only once the specimen itself has arrived: an email, or being told where to send it, stays private (who asked is
# not public). Review 2026-11-08.
PUBLIC_FROM = {
    Specimen.Status.RECEIVED,
    Specimen.Status.TUBED,
    Specimen.Status.SHIPPED,
    Specimen.Status.CHECKING,
    Specimen.Status.POSTED,
    Specimen.Status.NO_RESULT,
}
ENDED = (Specimen.Status.NO_RESULT, Specimen.Status.WITHDRAWN, Specimen.Status.DECLINED)

STEPS = [
    Specimen.Status.ASKED,
    Specimen.Status.INVITED,
    Specimen.Status.RECEIVED,
    Specimen.Status.TUBED,
    Specimen.Status.SHIPPED,
    Specimen.Status.CHECKING,
    Specimen.Status.POSTED,
]


def track(request):
    form = LookupForm(request.GET if "inat" in request.GET else None)
    ctx = {"form": form, "nav": "track", "searched": False}
    if form.is_bound and form.is_valid():
        ctx["searched"] = True
        code = form.cleaned_data["inat"]
        ctx["code"] = code
        ctx["looked_up"] = (
            f"observation number {code.value}" if code.kind == codes.INAT else f"field slip number {code.value}"
        )
        match = {"inat_id": code.value} if code.kind == codes.INAT else {"slip_number": code.value}
        # practice specimens are never public: answered as if not tracked
        sp = Specimen.objects.filter(practice=False, **match).select_related("plate").first()
        reached = {}
        if sp:
            for h in sp.history.all():
                reached.setdefault(h.status, h.at)
        if sp and (PUBLIC_FROM & (set(reached) | {sp.status})):
            ended = sp.status in ENDED
            order = {s: i for i, s in enumerate(STEPS)}
            # how far it got: the current step, or for an ended specimen the furthest step it reached
            idx = max((order[s] for s in reached if s in order), default=-1) if ended else order.get(sp.status, -1)
            ctx["sp"], ctx["ended"] = sp, ended
            ctx["steps"] = [
                {
                    "label": s.label,
                    "at": reached.get(s) if i <= idx else None,
                    "done": i <= idx,
                    "current": i == idx and not ended,
                }
                for i, s in enumerate(STEPS)
                if not (ended and i > idx)
            ]
    return render(request, "tracking/track.html", ctx)
