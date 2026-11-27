"""Public event list (no account needed)."""

from django.shortcuts import get_object_or_404, render

from .models import Event


def event_list(request):
    events = Event.objects.public().upcoming().select_related("group")
    return render(request, "events/list.html", {"events": events, "nav": "events"})


def event_detail(request, pk):
    event = get_object_or_404(Event.objects.public().select_related("group"), pk=pk)
    can_edit = request.user.is_authenticated and request.user.can_manage_group(event.group)
    return render(request, "events/detail.html", {"event": event, "nav": "events", "can_edit": can_edit})
