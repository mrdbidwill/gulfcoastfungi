"""Users, roles, and groups (BUILD_SPEC §3–4)."""

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models


class Group(models.Model):
    """An organization that runs events: a museum, a club, a park friends group."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    county = models.CharField(max_length=60, blank=True)
    state = models.CharField(max_length=2, blank=True, help_text="Two-letter code, e.g. AL")
    contact_email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    trusted = models.BooleanField(
        default=False, help_text="Trusted groups publish on save; others' events wait for an Admin"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create(self, email, password, **extra):
        if not email:
            raise ValueError("An email address is required")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role=User.Role.OWNER)
        return self._create(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        BASIC = "basic", "Basic"
        ADMIN = "admin", "Admin"
        OWNER = "owner", "Owner"

    username = None
    email = models.EmailField("email address", unique=True)
    display_name = models.CharField(
        max_length=80, blank=True, help_text="How the site shows your name (first name is fine)"
    )
    phone = models.CharField(max_length=30, blank=True)
    inat_login = models.CharField("iNaturalist login", max_length=60, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.BASIC)
    must_change_password = models.BooleanField(
        default=False, help_text="Set on accounts created with a temporary password"
    )
    tool_creator = models.BooleanField(
        default=False, help_text="May add guides, and edit their own, on the Guides pages"
    )
    tool_trusted = models.BooleanField(
        "trusted guide creator", default=False, help_text="Publishes guides directly; others' wait for an Admin"
    )
    created_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.display_name or self.email

    @property
    def is_admin(self):
        return self.role in (self.Role.ADMIN, self.Role.OWNER)

    @property
    def can_make_tools(self):
        return self.is_admin or self.tool_creator

    def planner_groups(self):
        return Group.objects.filter(memberships__user=self, memberships__role=Membership.Role.PLANNER)

    def can_manage_group(self, group):
        return self.is_admin or self.memberships.filter(group=group, role=Membership.Role.PLANNER).exists()


class Membership(models.Model):
    """A user's role inside one group. Event planner = add, edit, delete events of that group only."""

    class Role(models.TextChoices):
        MEMBER = "member", "Member"
        PLANNER = "planner", "Event planner"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "group")]

    def __str__(self):
        return f"{self.user} — {self.get_role_display()} of {self.group}"
