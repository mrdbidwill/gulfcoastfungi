"""Sequencing tracker (Will, 2026-11-08). The PROCESS between a collected specimen and its DNA result on iNaturalist:
email received -> told where to send it -> specimen received -> in a plate -> shipped to the lab -> sequence back,
being checked (Will, 2026-12-12: the diagram's steps 3 to 5) -> result posted.
This is the only record of plate and tube positions, for every specimen, Will's own included. iNaturalist holds the final
public record. The public lookup (by iNaturalist or field slip number) shows status only, never the submitter's name or email."""

import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

POSITION_RE = re.compile(r"^[A-H](?:[1-9]|1[0-2])$")
STRIPS = range(1, 13)  # a strip of 8 tubes is one column of the plate: strip 1 = column 1


def validate_position(value):
    if value and not POSITION_RE.match(value):
        raise ValidationError("Use a tube position from A1 to H12.")


class Plate(models.Model):
    class Orientation(models.TextChoices):
        H_TO_A = "HA", "H to A along each strip (MycoMap's 'Left to Right (H01, G01 … A01)')"
        A_TO_H = "AH", "A to H along each strip"

    class Status(models.TextChoices):
        FILLING = "filling", "Filling"
        SHIPPED = "shipped", "Shipped to the lab"
        RESULTS = "results", "Results posted"
        CLOSED = "closed", "Closed"

    name = models.CharField(max_length=40, unique=True, help_text="Our name for the plate, e.g. GCF-2026-01")
    mycomap_plate = models.CharField(
        "MycoMap plate name", max_length=80, blank=True, help_text="As it appears in your MycoMap lab panel"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.FILLING)
    orientation = models.CharField(
        "tube order",
        max_length=2,
        choices=Orientation.choices,
        default=Orientation.H_TO_A,
        help_text="The order Scan tubes fills each strip in. Can be changed only while the plate has no tubes.",
    )
    practice = models.BooleanField(default=False, help_text="For rehearsal: takes practice specimens only")
    skipped = models.JSONField(default=list, blank=True, help_text="Tubes left empty on purpose")
    verified_strips = models.JSONField(default=list, blank=True)
    scan_trail = models.JSONField(default=list, blank=True, help_text="Scan tubes' assignments and skips, for Undo")
    shipped_on = models.DateField(null=True, blank=True)
    note = models.TextField(blank=True, help_text="Internal; never shown publicly")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def snapshot(self):
        return {
            "name": self.name,
            "mycomap_plate": self.mycomap_plate,
            "status": self.status,
            "orientation": self.orientation,
            "practice": self.practice,
            "shipped_on": self.shipped_on.isoformat() if self.shipped_on else None,
        }

    @property
    def rows(self):
        """Tube rows in the order each strip is filled."""
        return "HGFEDCBA" if self.orientation == self.Orientation.H_TO_A else "ABCDEFGH"

    def order(self):
        """All 96 positions in fill order: strip 1 (column 1) first, along the strip in the plate's orientation."""
        return [f"{r}{c}" for c in STRIPS for r in self.rows]

    def tube_in_strip(self, pos):
        return self.rows.index(pos[0]) + 1

    def has_tubes(self):
        return bool(self.skipped) or self.specimens.exclude(position="").exists()

    def by_position(self):
        return {s.position: s for s in self.specimens.exclude(position="")}

    def next_empty(self, by_pos=None):
        by_pos = self.by_position() if by_pos is None else by_pos
        return next((p for p in self.order() if p not in by_pos and p not in self.skipped), None)

    def strip_specimens(self, strip, by_pos=None):
        """The specimens of one strip, in fill order (left-empty tubes left out)."""
        by_pos = self.by_position() if by_pos is None else by_pos
        return [by_pos[p] for p in self.order() if int(p[1:]) == strip and p in by_pos]

    def unverify(self, *positions):
        """A strip whose tubes change must be verified again. Returns the strips whose mark was cleared."""
        strips = {int(p[1:]) for p in positions if p}
        cleared = sorted(strips & set(self.verified_strips))
        if cleared:
            self.verified_strips = [s for s in self.verified_strips if s not in strips]
            self.save(update_fields=["verified_strips", "updated_at"])
        return cleared


class Specimen(models.Model):
    class Status(models.TextChoices):
        ASKED = "asked", "Email received"
        INVITED = "invited", "Told where to send it"
        RECEIVED = "received", "Specimen received"
        TUBED = "tubed", "In a plate"
        SHIPPED = "shipped", "Shipped to the lab"
        CHECKING = "checking", "Sequence back; being checked"
        POSTED = "posted", "Result posted on iNaturalist"
        NO_RESULT = "no_result", "No result"
        WITHDRAWN = "withdrawn", "Withdrawn"
        DECLINED = "declined", "Not accepted"

    IN_PLATE = (Status.TUBED, Status.SHIPPED, Status.CHECKING, Status.POSTED, Status.NO_RESULT)

    slip_number = models.CharField(
        "Field slip number", max_length=30, blank=True, help_text="As printed on the slip, e.g. AL26-00018"
    )
    inat_id = models.PositiveBigIntegerField(
        "iNaturalist observation number",
        unique=True,
        null=True,
        blank=True,
        help_text="Needed for the public status page. Can be added later.",
    )
    submitter_name = models.CharField("sent by", max_length=120, help_text="Private")
    submitter_email = models.EmailField("email", blank=True, help_text="Private")
    submitter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="specimens",
        help_text="Optional site account (for a later 'my specimens' list)",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ASKED)
    plate = models.ForeignKey(Plate, null=True, blank=True, on_delete=models.PROTECT, related_name="specimens")
    position = models.CharField(
        "tube position", max_length=3, blank=True, validators=[validate_position], help_text="A1 to H12"
    )
    practice = models.BooleanField(
        default=False, help_text="For rehearsal: goes only in a practice plate; never public"
    )
    received_on = models.DateField("specimen received on", null=True, blank=True)
    public_note = models.CharField(
        max_length=200, blank=True, help_text="Shown on the public status page. No names or contact details."
    )
    note = models.TextField(blank=True, help_text="Internal; never shown publicly")
    status_changed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["plate", "position"],
                condition=Q(plate__isnull=False) & ~Q(position=""),
                name="one_specimen_per_tube",
            ),
            models.UniqueConstraint(fields=["slip_number"], condition=~Q(slip_number=""), name="one_specimen_per_slip"),
        ]

    def __str__(self):
        if self.inat_id:
            return f"iNat {self.inat_id}"
        if self.slip_number:
            return f"Slip {self.slip_number}"
        return f"Specimen #{self.pk} ({self.submitter_name})"

    def save(self, *args, **kwargs):
        self.slip_number = (self.slip_number or "").strip().upper()
        super().save(*args, **kwargs)

    def clean(self):
        self.slip_number = (self.slip_number or "").strip().upper()
        self.position = (self.position or "").strip().upper()
        if self.position and not self.plate_id:
            raise ValidationError({"position": "Choose the plate first."})
        if self.status in self.IN_PLATE and not self.plate_id:
            raise ValidationError({"plate": "This status needs a plate."})
        if self.plate_id and self.plate.practice != self.practice:
            raise ValidationError({"plate": practice_mismatch(self.practice)})

    @property
    def numbers(self):
        """The specimen's numbers, for screens: slip and iNaturalist."""
        return (
            " · ".join(x for x in (self.slip_number, f"iNaturalist {self.inat_id}" if self.inat_id else "") if x)
            or f"Specimen #{self.pk}"
        )

    def snapshot(self):
        return {
            "slip_number": self.slip_number,
            "inat_id": self.inat_id,
            "practice": self.practice,
            "status": self.status,
            "plate": self.plate_id,
            "position": self.position,
            "received_on": self.received_on.isoformat() if self.received_on else None,
            "public_note": self.public_note,
        }

    @property
    def inat_url(self):
        return f"https://www.inaturalist.org/observations/{self.inat_id}" if self.inat_id else ""


def practice_mismatch(specimen_is_practice):
    if specimen_is_practice:
        return "This is a practice specimen: it can go only in a practice plate."
    return "This is a real specimen: it cannot go in a practice plate."


class StatusChange(models.Model):
    """One row per status reached; drives the public timeline."""

    specimen = models.ForeignKey(Specimen, on_delete=models.CASCADE, related_name="history")
    status = models.CharField(max_length=10, choices=Specimen.Status.choices)
    at = models.DateTimeField(auto_now_add=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["at", "pk"]

    def __str__(self):
        return f"{self.specimen}: {self.get_status_display()}"
