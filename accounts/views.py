"""Admin-only people screens: list, add (temporary password shown once), edit role and planner groups."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from audit.models import log

from .forms import PersonForm
from .models import User


def admin_required(view):
    def wrapped(request, *a, **k):
        if not request.user.is_admin:
            raise PermissionDenied
        return view(request, *a, **k)

    return login_required(wrapped)


@admin_required
def people(request):
    users = User.objects.prefetch_related("memberships__group")
    return render(request, "manage/people.html", {"people": users, "nav": "manage"})


@admin_required
def person_add(request):
    form = PersonForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        log(request, "user.create", user, role=user.role, planner_of=[g.name for g in user.planner_groups()])
        messages.success(request, f"Added {user.email}. Temporary password (shown once): {form.temp_password}")
        return redirect("people")
    return render(request, "manage/person_form.html", {"form": form, "nav": "manage"})


@admin_required
def person_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    before = {"role": user.role, "active": user.is_active, "planner_of": sorted(g.name for g in user.planner_groups())}
    form = PersonForm(request.POST or None, instance=user, actor=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        after = {
            "role": user.role,
            "active": user.is_active,
            "planner_of": sorted(g.name for g in user.planner_groups()),
        }
        if before != after:
            log(request, "role.change", user, before=before, after=after)
        messages.success(request, f"Saved {user.email}.")
        return redirect("people")
    return render(request, "manage/person_form.html", {"form": form, "person": user, "nav": "manage"})
