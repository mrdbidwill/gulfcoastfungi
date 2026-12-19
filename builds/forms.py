from django import forms
from django.utils.text import slugify

from accounts.models import User
from pages.inat_help import EATING

from . import images
from .models import Part, Photo, ProblemReport, Question, Section, Step, Tool, Version, Video


class ToolForm(forms.ModelForm):
    class Meta:
        model = Tool
        fields = ["name", "creator_name", "owner", "original_url", "hidden"]

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user.is_admin:
            self.fields["owner"].queryset = User.objects.filter(is_active=True)
            self.fields["owner"].initial = user
        else:
            for admin_only in ("owner", "original_url", "hidden"):
                del self.fields[admin_only]
            self.instance.owner = self.instance.owner if self.instance.pk else user
            self.fields["creator_name"].initial = user.display_name

    def clean(self):
        """The names of a published tool show at once, so here they get the check a version gets when published."""
        data = super().clean()
        live = self.instance.pk and self.instance.published.exists()
        if live and not self.user.is_admin:
            for field in ("name", "creator_name"):
                if EATING.search(data.get(field, "")):
                    self.add_error(
                        field, "This site says nothing about eating fungi. Ask an admin to make this change."
                    )
        return data

    def clean_original_url(self):
        url = self.cleaned_data["original_url"]
        if url and not (url.startswith("https://") or (url.startswith("/") and not url.startswith("//"))):
            raise forms.ValidationError("Start with https:// or, for a page on this site, with /")
        return url

    def save(self, commit=True):
        tool = super().save(commit=False)
        if not tool.slug:
            base = slug = slugify(tool.name)[:70] or "tool"
            n = 1
            while Tool.objects.filter(slug=slug).exists():
                n += 1
                slug = f"{base}-{n}"
            tool.slug = slug
        tool.save()
        return tool


class VersionForm(forms.ModelForm):
    class Meta:
        model = Version
        fields = ["number", "tagline", "intro", "license", "what_changed"]
        widgets = {"intro": forms.Textarea(attrs={"rows": 6}), "what_changed": forms.Textarea(attrs={"rows": 3})}

    def clean_number(self):
        number = self.cleaned_data["number"]
        if self.instance.tool.versions.filter(number=number).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This tool already has a version with that number.")
        return number


class PartForm(forms.ModelForm):
    class Meta:
        model = Part
        fields = ["name", "quantity", "source", "source_url", "comment"]


class VideoForm(forms.ModelForm):
    class Meta:
        model = Video
        fields = ["title", "url", "note"]


class StepForm(forms.ModelForm):
    class Meta:
        model = Step
        fields = ["title", "text"]
        widgets = {"text": forms.Textarea(attrs={"rows": 6})}


class SectionForm(forms.ModelForm):
    class Meta:
        model = Section
        fields = ["heading", "byline", "text", "placement"]
        widgets = {"text": forms.Textarea(attrs={"rows": 12})}


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ["question", "answer"]
        widgets = {"answer": forms.Textarea(attrs={"rows": 6})}


class PhotoForm(forms.ModelForm):
    file = forms.FileField(
        label="Photo",
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp", "data-shrink": ""}),
        help_text="JPEG, PNG or WebP. It is made smaller, and hidden data such as the place it was taken is removed.",
    )
    goes_with = forms.ChoiceField(label="Show it with", required=False)

    class Meta:
        model = Photo
        fields = ["alt", "caption"]

    field_order = ["file", "goes_with", "alt", "caption"]

    def __init__(self, *args, goes_with="", **kwargs):
        super().__init__(*args, **kwargs)
        v = self.instance.version
        self.fields["goes_with"].choices = [
            ("", "The top of the page"),
            ("Steps", [(f"step-{s.pk}", f"{n}. {s}") for n, s in enumerate(v.steps.all(), 1)]),
            ("Sections", [(f"section-{s.pk}", str(s)) for s in v.sections.all()]),
            ("Videos", [(f"video-{s.pk}", str(s)) for s in v.videos.all()]),
        ]
        if self.instance.pk:
            self.fields["file"].required = False
            self.fields["file"].label = "Replace the photo"
            goes_with = next((f"{p}-{i}" for p in Photo.PARENTS if (i := getattr(self.instance, f"{p}_id"))), "")
        self.fields["goes_with"].initial = goes_with

    def clean(self):
        data = super().clean()
        if data.get("file") and not self.errors:
            try:
                self.instance.image = images.store(data["file"])
            except images.BadPhoto as e:
                self.add_error("file", str(e))
        return data

    def save(self, commit=True):
        kind, _, pk = self.cleaned_data["goes_with"].partition("-")
        for parent in Photo.PARENTS:
            setattr(self.instance, f"{parent}_id", int(pk) if parent == kind else None)
        return super().save(commit)


class ProblemForm(forms.ModelForm):
    class Meta:
        model = ProblemReport
        fields = ["text"]
        widgets = {"text": forms.Textarea(attrs={"rows": 6})}


FORMS = {
    "part": PartForm,
    "video": VideoForm,
    "step": StepForm,
    "section": SectionForm,
    "question": QuestionForm,
    "photo": PhotoForm,
}
