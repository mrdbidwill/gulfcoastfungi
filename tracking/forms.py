import re

from django import forms

from .models import Plate, Specimen


class SpecimenForm(forms.ModelForm):
    class Meta:
        model = Specimen
        fields = [
            "inat_id",
            "submitter_name",
            "submitter_email",
            "status",
            "plate",
            "position",
            "received_on",
            "public_note",
            "note",
        ]
        widgets = {"received_on": forms.DateInput(attrs={"type": "date"}), "note": forms.Textarea(attrs={"rows": 3})}

    def clean_position(self):
        return (self.cleaned_data.get("position") or "").strip().upper()


class PlateForm(forms.ModelForm):
    class Meta:
        model = Plate
        fields = ["name", "mycomap_plate", "status", "shipped_on", "note"]
        widgets = {"shipped_on": forms.DateInput(attrs={"type": "date"}), "note": forms.Textarea(attrs={"rows": 3})}


class LookupForm(forms.Form):
    inat = forms.CharField(label="iNaturalist observation number", max_length=200)

    def clean_inat(self):
        raw = self.cleaned_data["inat"].strip()
        m = re.search(r"(\d{1,15})/?(?:[?#].*)?$", raw, re.ASCII)  # a bare number or a pasted observation link
        if not m:
            raise forms.ValidationError("Enter the number, for example 312345678, or paste the observation's web link.")
        return int(m.group(1))
