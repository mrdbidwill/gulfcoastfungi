from django import forms
from django.utils import timezone

from .models import Event

MAX_DESCRIPTION = 1500
MAX_UPCOMING_PER_GROUP = 8
MAX_NEW_PER_WEEK = 5
POSTING_RULE = (
    "Events here are in-person mycology and natural-history gatherings run by your group: forays, meetings, "
    "talks, drying and labeling days. Plain text only. No sales or promotions, and nothing about consuming "
    "mushrooms. Gulf Coast Fungi may edit or remove any listing; every change is logged with who made it."
)


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ["group", "title", "starts_at", "ends_at", "where", "description", "contact_email", "published"]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "description": forms.Textarea(attrs={"rows": 6, "maxlength": MAX_DESCRIPTION}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        groups = self.fields["group"].queryset if user.is_admin else user.planner_groups()
        self.fields["group"].queryset = groups
        if groups.count() == 1:
            self.fields["group"].initial = groups.first()
            self.fields["group"].widget = forms.HiddenInput()
        for f in ("starts_at", "ends_at"):
            self.fields[f].input_formats = ["%Y-%m-%dT%H:%M"]

    def clean_description(self):
        d = self.cleaned_data.get("description", "")
        if len(d) > MAX_DESCRIPTION:
            raise forms.ValidationError(f"Keep the description under {MAX_DESCRIPTION} characters.")
        return d

    def clean(self):
        data = super().clean()
        g = data.get("group")
        if g and self.instance.pk is None and not self.user.is_admin:
            week_ago = timezone.now() - timezone.timedelta(days=7)
            if Event.objects.filter(created_by=self.user, created_at__gte=week_ago).count() >= MAX_NEW_PER_WEEK:
                raise forms.ValidationError(
                    f"You have added {MAX_NEW_PER_WEEK} events this week; please wait a few days or write to contact@gulfcoastfungi.com."
                )
            if Event.objects.live().upcoming().filter(group=g).count() >= MAX_UPCOMING_PER_GROUP:
                raise forms.ValidationError(
                    f"Your group already has {MAX_UPCOMING_PER_GROUP} upcoming events listed, which is the limit."
                )
        if g and not g.trusted and not self.user.is_admin:
            data["published"] = False  # held for an Admin until the group is trusted
        s, e = data.get("starts_at"), data.get("ends_at")
        if s and e and e < s:
            self.add_error("ends_at", "The end time is before the start time.")
        if s and self.instance.pk is None and s < timezone.now() - timezone.timedelta(days=1):
            self.add_error("starts_at", "That date is in the past. Check the year.")
        return data
