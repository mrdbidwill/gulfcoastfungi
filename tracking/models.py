"""Sequencing tracker (Will, 2026-11-08). The PROCESS between a collected specimen and its DNA result on iNaturalist:
email received -> invited -> specimen received -> in a plate -> shipped to the lab -> result posted.
This is the only record of plate and tube positions, for every specimen, Will's own included. iNaturalist holds the final
public record. The public lookup (by iNaturalist number) shows status only, never the submitter's name or email."""

import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

POSITION_RE = re.compile(r"^[A-H](?:[1-9]|1[0-2])$")


def validate_position(value):
    if value and not POSITION_RE.match(value):
        raise ValidationError("Use a tube position from A1 to H12.")


class Plate(models.Model):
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
            "shipped_on": self.shipped_on.isoformat() if self.shipped_on else None,
        }


class Specimen(models.Model):
    class Status(models.TextChoices):
        ASKED = "asked", "Email received"
        INVITED = "invited", "Invited"
        RECEIVED = "received", "Specimen received"
        TUBED = "tubed", "In a plate"
        SHIPPED = "shipped", "Shipped to the lab"
        POSTED = "posted", "Result posted on iNaturalist"
        NO_RESULT = "no_result", "No result"
        WITHDRAWN = "withdrawn", "Withdrawn"
        DECLINED = "declined", "Not accepted"

    IN_PLATE = (Status.TUBED, Status.SHIPPED, Status.POSTED, Status.NO_RESULT)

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
            )
        ]

    def __str__(self):
        return f"iNat {self.inat_id}" if self.inat_id else f"Specimen #{self.pk} ({self.submitter_name})"

    def clean(self):
        self.position = (self.position or "").strip().upper()
        if self.position and not self.plate_id:
            raise ValidationError({"position": "Choose the plate first."})
        if self.status in self.IN_PLATE and not self.plate_id:
            raise ValidationError({"plate": "This status needs a plate."})

    def snapshot(self):
        return {
            "inat_id": self.inat_id,
            "status": self.status,
            "plate": self.plate_id,
            "position": self.position,
            "received_on": self.received_on.isoformat() if self.received_on else None,
            "public_note": self.public_note,
        }

    @property
    def inat_url(self):
        return f"https://www.inaturalist.org/observations/{self.inat_id}" if self.inat_id else ""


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
