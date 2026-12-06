from django import forms

from . import codes
from .models import Plate, Specimen

SPECIMEN_FIELDS = [
    "slip_number",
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


class SpecimenForm(forms.ModelForm):
    """Takes a scan: the slip field reads a slip number, the iNaturalist field a number or an observation link."""

    inat_id = forms.CharField(
        label="iNaturalist observation number",
        required=False,
        max_length=200,
        help_text="The number, or scan or paste the observation's link. Needed for the public status page; can be "
        "added later.",
    )

    class Meta:
        model = Specimen
        fields = SPECIMEN_FIELDS
        widgets = {"received_on": forms.DateInput(attrs={"type": "date"}), "note": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, adding=False, **kwargs):
        super().__init__(*args, **kwargs)
        if adding:
            self.fields["practice"] = forms.BooleanField(
                label="Practice specimen",
                required=False,
                help_text="For rehearsal: goes only in a practice plate and never appears on the public Track page.",
            )
        for name in ("slip_number", "inat_id"):
            self.fields[name].widget.attrs.update(autocomplete="off", spellcheck="false")

    def clean_slip_number(self):
        raw = self.cleaned_data.get("slip_number") or ""
        if not raw.strip():
            return ""
        code = codes.read(raw)
        if not code or code.kind != codes.SLIP:
            raise forms.ValidationError("Enter the slip number as printed, for example AL26-00018.")
        return code.value

    def clean_inat_id(self):
        raw = self.cleaned_data.get("inat_id") or ""
        if not raw.strip():
            return None
        code = codes.read(raw)
        if not code or code.kind != codes.INAT:
            raise forms.ValidationError("Enter the number, for example 312345678, or scan or paste the link.")
        return code.value

    def clean_position(self):
        return (self.cleaned_data.get("position") or "").strip().upper()

    def _post_clean(self):
        if "practice" in self.fields:
            self.instance.practice = bool(self.cleaned_data.get("practice"))
        super()._post_clean()


class PlateForm(forms.ModelForm):
    class Meta:
        model = Plate
        fields = ["name", "mycomap_plate", "orientation", "status", "shipped_on", "note"]
        widgets = {"shipped_on": forms.DateInput(attrs={"type": "date"}), "note": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields["practice"] = forms.BooleanField(
                label="Practice plate",
                required=False,
                help_text="For rehearsal: takes practice specimens only. Delete it in Django admin when done.",
            )
        elif self.instance.has_tubes():
            self.fields["orientation"].disabled = True
            self.fields["orientation"].help_text = "Locked: the plate already has tubes."

    def _post_clean(self):
        if "practice" in self.fields:
            self.instance.practice = bool(self.cleaned_data.get("practice"))
        super()._post_clean()


class LookupForm(forms.Form):
    inat = forms.CharField(label="iNaturalist observation number or field slip number", max_length=200)

    def clean_inat(self):
        code = codes.read(self.cleaned_data["inat"])
        if not code:
            raise forms.ValidationError(
                "Enter the observation number, for example 312345678, the observation's web link, or the field slip "
                "number, for example AL26-00018."
            )
        return code


class ScanForm(forms.Form):
    code = forms.CharField(label="Scan a bag", max_length=200)
