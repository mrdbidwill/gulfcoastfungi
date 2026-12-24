import secrets

from django import forms

from .models import Group, Membership, User


class PersonForm(forms.ModelForm):
    planner_of = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(), required=False, label="Event planner for", widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = User
        fields = ["email", "display_name", "phone", "inat_login", "role", "tool_creator", "tool_trusted", "is_active"]

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        if actor.role != User.Role.OWNER:
            self.fields["role"].choices = [c for c in self.fields["role"].choices if c[0] != User.Role.OWNER]
        if self.instance.pk:
            self.fields["planner_of"].initial = self.instance.planner_groups()

    def clean_role(self):
        role = self.cleaned_data["role"]
        if self.instance.pk and self.instance == self.actor and role != self.actor.role:
            raise forms.ValidationError("You cannot change your own role.")
        return role

    def clean(self):
        data = super().clean()
        if data.get("tool_trusted") and not data.get("tool_creator"):
            self.add_error("tool_trusted", "Only a guide creator can be trusted: check both.")
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        temp = None
        if user.pk is None:
            temp = secrets.token_urlsafe(9)
            user.set_password(temp)
            user.must_change_password = True
            user.created_by = self.actor
        user.save()
        wanted = set(self.cleaned_data["planner_of"].values_list("pk", flat=True))
        Membership.objects.filter(user=user, role=Membership.Role.PLANNER).exclude(group__in=wanted).delete()
        for g in wanted:
            Membership.objects.update_or_create(user=user, group_id=g, defaults={"role": Membership.Role.PLANNER})
        self.temp_password = temp
        return user
