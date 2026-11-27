from allauth.account.signals import password_changed, password_reset, user_logged_in
from django.dispatch import receiver

from audit.models import log


@receiver(password_changed)
@receiver(password_reset)
def clear_must_change(sender, request, user, **kwargs):
    if user.must_change_password:
        user.must_change_password = False
        user.save(update_fields=["must_change_password"])
    log(request, "password.changed", user)


@receiver(user_logged_in)
def note_login(sender, request, user, **kwargs):
    log(request, "login", user)
