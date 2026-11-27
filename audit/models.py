"""Audit log (BUILD_SPEC §9): who did what, when, from where — role changes, event add/edit/delete, logins."""

from django.conf import settings
from django.db import models


class AuditEntry(models.Model):
    at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_entries"
    )
    action = models.CharField(max_length=60, db_index=True)  # e.g. event.create, event.delete, role.change, login
    target_type = models.CharField(max_length=40, blank=True)
    target_id = models.CharField(max_length=40, blank=True)
    target_label = models.CharField(max_length=200, blank=True)
    detail = models.JSONField(default=dict, blank=True)  # before/after values for edits
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-at"]
        verbose_name_plural = "audit entries"

    def __str__(self):
        return f"{self.at:%Y-%m-%d %H:%M} {self.actor} {self.action} {self.target_label}"


def client_ip(request):
    """The visitor's address. nginx appends it as the LAST X-Forwarded-For entry; earlier entries come from the
    client and can be anything, so they are never used."""
    forwarded = [a.strip() for a in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if a.strip()]
    return forwarded[-1] if forwarded else request.META.get("REMOTE_ADDR")


def log(request, action, target=None, **detail):
    actor = getattr(request, "user", None)
    if actor is not None and not actor.is_authenticated:
        actor = None
    ip = client_ip(request) if request is not None else None
    return AuditEntry.objects.create(
        actor=actor,
        action=action,
        ip=ip,
        target_type=type(target).__name__ if target is not None else "",
        target_id=str(getattr(target, "pk", "") or ""),
        target_label=str(target) if target is not None else "",
        detail=detail,
    )
