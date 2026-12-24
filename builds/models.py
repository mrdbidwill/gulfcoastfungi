"""The Tools section (docs/DECISIONS.md 2026-12-19): tools made by invited creators, each with parts, steps, photos,
videos, sections of text, and questions and answers. A tool is edited as a private draft version; publishing locks the
version, and the published versions are its history. The app is named builds because tools/ holds the data scripts."""

import hashlib
import re
import secrets

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models, transaction
from django.db.models import Prefetch
from django.urls import reverse

from pages.inat_help import EATING

# Tools allow taste words: tasting a small piece and spitting it out is part of identifying a mushroom, not eating
# (Will, 2026-12-23). "Tasty" and every other word in EATING still send a version for review.
TOOL_WORDS = re.compile(EATING.pattern.replace("tast(e|es|ed|ing|y)", "tasty"), re.IGNORECASE)


def _token():
    return secrets.token_urlsafe(24)


class ToolQuerySet(models.QuerySet):
    def public(self):
        return self.filter(hidden=False, versions__state=Version.State.PUBLISHED).distinct()


class Tool(models.Model):
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    creator_name = models.CharField(
        "creator's name",
        max_length=120,
        help_text="Shown on the page as the guide's maker, and credited in its license",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="tools",
        verbose_name="account that edits it",
    )
    original_url = models.CharField(
        "original page", max_length=200, blank=True, help_text="An earlier page about this guide to link to, if any"
    )
    hidden = models.BooleanField(default=False, help_text="Takes the guide and all its versions off the site")
    preview_token = models.CharField(max_length=40, unique=True, default=_token, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ToolQuerySet.as_manager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("tool", args=[self.slug])

    def editable_by(self, user):
        return user.is_authenticated and (user.is_admin or (user.tool_creator and self.owner_id == user.pk))

    def renew_preview(self):
        """A new private link; the old one stops working."""
        self.preview_token = _token()
        self.save(update_fields=["preview_token"])

    @property
    def published(self):
        return self.versions.filter(state=Version.State.PUBLISHED).order_by("-published_at")

    @property
    def current(self):
        return self.published.first()

    @property
    def open_version(self):
        return self.versions.exclude(state=Version.State.PUBLISHED).first()


class Version(models.Model):
    class State(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Waiting for review"
        PUBLISHED = "published", "Published"

    class License(models.TextChoices):
        CC_BY = "cc-by", "CC BY 4.0: anyone may reuse it, with credit"
        CC_BY_SA = "cc-by-sa", "CC BY-SA 4.0: reuse with credit, shared under the same license"
        CC_BY_NC = "cc-by-nc", "CC BY-NC 4.0: reuse with credit, not commercially"
        CC0 = "cc0", "CC0: no rights reserved"
        RESERVED = "reserved", "All rights reserved: shown here with the creator's permission"

    LICENSE_LINKS = {
        "cc-by": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
        "cc-by-sa": ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
        "cc-by-nc": ("CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/"),
        "cc0": ("CC0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    }

    tool = models.ForeignKey(Tool, on_delete=models.CASCADE, related_name="versions")
    number = models.CharField(
        "version number",
        max_length=12,
        default="1.0",
        validators=[RegexValidator(r"^\d{1,4}(\.\d{1,3}){0,2}$", "Use numbers and dots, such as 1.1")],
    )
    state = models.CharField(max_length=10, choices=State.choices, default=State.DRAFT)
    tagline = models.CharField("one-line summary", max_length=200, blank=True)
    intro = models.TextField("introduction", blank=True, max_length=5000)
    license = models.CharField(max_length=10, choices=License.choices, blank=True)
    what_changed = models.TextField(
        blank=True, max_length=1000, help_text="For the version history. Needed from the second version on."
    )
    review_note = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["tool", "number"], name="one_version_per_number"),
            models.UniqueConstraint(
                fields=["tool"], condition=~models.Q(state="published"), name="one_open_version_per_tool"
            ),
        ]

    def __str__(self):
        return f"{self.tool} v{self.number}"

    @property
    def license_link(self):
        return self.LICENSE_LINKS.get(self.license)

    def contents(self):
        """Everything a page shows, in order, without reading the photos' bytes."""
        shown = Photo.objects.select_related("image").defer("image__data")
        with_photos = Prefetch("photos", queryset=shown)
        sections = list(self.sections.prefetch_related(with_photos))
        return {
            "top_photos": shown.filter(version=self, step=None, section=None, video=None),
            "videos": self.videos.prefetch_related(with_photos),
            "before": [s for s in sections if s.placement == Section.Placement.BEFORE],
            "parts": self.parts.all(),
            "steps": self.steps.prefetch_related(with_photos),
            "after": [s for s in sections if s.placement == Section.Placement.AFTER],
            "questions": self.questions.all(),
        }

    def problems(self):
        """What must be done before this version can be published."""
        found = []
        if not self.license:
            found.append("Choose a license under Edit introduction and license.")
        if not (self.steps.exists() or self.sections.exists()):
            found.append("Add at least one step or section.")
        if self.tool.published.exists() and not self.what_changed.strip():
            found.append(
                "Say what changed since the last version: the What changed box under Edit introduction and license."
            )
        return found

    def flagged_words(self):
        """Words that may break the site's rule against anything about eating fungi; an admin looks before they show."""
        texts = [self.tool.name, self.tool.creator_name, self.tagline, self.intro, self.what_changed]
        for kind in KINDS.values():
            for item in kind.objects.filter(version=self):
                texts += [getattr(item, f) for f in kind.TEXT_FIELDS]
        return sorted({m.group().lower() for t in texts for m in TOOL_WORDS.finditer(t)})

    def stamp(self):
        """Changes whenever anything the page shows changes, so that only what was looked at can be published."""
        own = ("number", "tagline", "intro", "license", "what_changed")
        seen = [self.tool.name, self.tool.creator_name, self.tool.original_url, *(getattr(self, f) for f in own)]
        for kind in KINDS.values():
            seen += kind.objects.filter(version=self).order_by("pk").values_list()
        return hashlib.sha256(repr(seen).encode()).hexdigest()

    @transaction.atomic
    def copy_to_draft(self, number):
        """A new draft with the same contents. Photos are shared, not copied: a stored photo never changes."""
        fields = ("tagline", "intro", "license")
        draft = Version.objects.create(tool=self.tool, number=number, **{f: getattr(self, f) for f in fields})
        copied = {}
        for name in ("part", "video", "step", "section", "question", "photo"):
            for item in KINDS[name].objects.filter(version=self):
                old = item.pk
                item.pk, item._state.adding, item.version = None, True, draft
                if name == "photo":
                    for parent in Photo.PARENTS:
                        if was := getattr(item, f"{parent}_id"):
                            setattr(item, f"{parent}_id", copied[parent, was])
                item.save()
                copied[name, old] = item.pk
        return draft


class Item(models.Model):
    """One movable thing in a version. Items of the same kind (and place) are kept in order by position."""

    GROUP = ()  # fields that split a kind into separately ordered lists
    TEXT_FIELDS = ()
    position = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        abstract = True
        ordering = ["position", "pk"]

    def siblings(self):
        return type(self).objects.filter(version=self.version, **{f: getattr(self, f) for f in self.GROUP})

    @transaction.atomic
    def place(self, index):
        """Put this item at that index among its siblings and renumber them."""
        Version.objects.select_for_update().get(pk=self.version_id)
        others = list(self.siblings().exclude(pk=self.pk))
        others.insert(max(0, index), self)
        for n, item in enumerate(others, 1):
            type(self).objects.filter(pk=item.pk).update(position=n)

    def index(self):
        return list(self.siblings().values_list("pk", flat=True)).index(self.pk)


class Part(Item):
    TEXT_FIELDS = ("name", "quantity", "source", "comment")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="parts")
    name = models.CharField("part or supply", max_length=160)
    quantity = models.CharField(max_length=40, blank=True)
    source = models.CharField("where to get it", max_length=120, blank=True, help_text="A store or maker")
    source_url = models.URLField("link to it", max_length=500, blank=True)
    comment = models.CharField(max_length=400, blank=True)

    class Meta(Item.Meta):
        pass

    def __str__(self):
        return self.name


class Video(Item):
    TEXT_FIELDS = ("title", "note")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="videos")
    title = models.CharField(max_length=160)
    url = models.URLField("address of the video", max_length=500)
    note = models.CharField(max_length=400, blank=True, help_text="For example, whether it needs a sign-in to watch")

    class Meta(Item.Meta):
        pass

    def __str__(self):
        return self.title


class Step(Item):
    TEXT_FIELDS = ("title", "text")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="steps")
    title = models.CharField("what to do", max_length=200)
    text = models.TextField("details", blank=True, max_length=5000)

    class Meta(Item.Meta):
        pass

    def __str__(self):
        return self.title


class Section(Item):
    class Placement(models.TextChoices):
        BEFORE = "before", "Before the parts and steps"
        AFTER = "after", "After the steps"

    GROUP = ("placement",)
    TEXT_FIELDS = ("heading", "byline", "text")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="sections")
    heading = models.CharField(max_length=160)
    byline = models.CharField("name and date", max_length=160, blank=True)
    text = models.TextField(max_length=10000)
    placement = models.CharField("where it goes", max_length=6, choices=Placement.choices, default=Placement.BEFORE)

    class Meta(Item.Meta):
        pass

    def __str__(self):
        return self.heading


class Question(Item):
    """An entry in the guide's FAQ: a general question and its answer, without names."""

    TEXT_FIELDS = ("question", "answer")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="questions")
    question = models.CharField(max_length=300)
    answer = models.TextField(max_length=5000)

    class Meta(Item.Meta):
        pass

    def __str__(self):
        return self.question


class Image(models.Model):
    """A photo as the site serves it: resized, without the camera's hidden data (builds/images.py). Kept in the
    database so the nightly backup holds it. Never changed once stored; the name cannot be guessed."""

    name = models.CharField(max_length=40, unique=True, default=_token)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    data = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("tool_photo", args=[self.name])


class Photo(Item):
    PARENTS = ("step", "section", "video")
    GROUP = PARENTS
    TEXT_FIELDS = ("alt", "caption")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="photos")
    step = models.ForeignKey(Step, null=True, blank=True, on_delete=models.CASCADE, related_name="photos")
    section = models.ForeignKey(Section, null=True, blank=True, on_delete=models.CASCADE, related_name="photos")
    video = models.ForeignKey(Video, null=True, blank=True, on_delete=models.CASCADE, related_name="photos")
    image = models.ForeignKey(Image, on_delete=models.PROTECT, related_name="photos")
    alt = models.CharField(
        "description for people who cannot see it", max_length=250, help_text="What the photo shows, in a few words"
    )
    caption = models.CharField(max_length=300, blank=True)

    class Meta(Item.Meta):
        pass

    def __str__(self):
        return self.caption or self.alt


class ProblemReport(models.Model):
    """A creator telling the admin that something in Manage, Tools does not work. Kept here as well as emailed, so it is
    not lost if the mail fails."""

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    text = models.TextField(
        "What went wrong?", max_length=3000, help_text="What you were trying to do, and what happened instead"
    )
    page = models.CharField(max_length=200, blank=True)
    browser = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    done = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reporter}, {self.created_at:%Y-%m-%d}: {self.text[:60]}"


KINDS = {
    "part": Part,
    "video": Video,
    "step": Step,
    "section": Section,
    "question": Question,
    "photo": Photo,
}


def delete_unused_images():
    """Photos no version shows any more (after a photo or a draft is deleted)."""
    Image.objects.filter(photos=None).defer("data").delete()
