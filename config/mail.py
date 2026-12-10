"""Outgoing mail: notice when the relay refuses mail, and keep error emails inside the relay's daily quota.

The relay (Resend, free plan) allows 100 emails a day, shared by three sites, and refuses the rest without telling
anyone (DECISIONS.md, 2026-12-10). So:
- EmailBackend records any send that fails; /health/mail/ shows "mail ok" or "mail failing", and an outside monitor
  (UptimeRobot, which does not send through Resend) watches that page.
- ThrottledAdminEmailHandler sends each distinct error at most once an hour and at most ERRORS_PER_DAY a day (UTC
  day, as Resend counts), so a burst of errors cannot use up the quota that password resets need.
"""

import hashlib
import logging

from django.core.cache import cache
from django.core.mail.backends.smtp import EmailBackend as SMTPBackend
from django.http import HttpResponse
from django.utils import timezone
from django.utils.log import AdminEmailHandler
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

FAILING_KEY = "mail:failing"
FAILING_FOR = 24 * 60 * 60  # a failure shows for a day unless a later send succeeds
SAME_ERROR_EVERY = 60 * 60
ERRORS_PER_DAY = 10

log = logging.getLogger(__name__)


def _note_failure(reason):
    try:
        cache.set(FAILING_KEY, f"{timezone.now():%Y-%m-%d %H:%M} UTC, {reason}", FAILING_FOR)
    except Exception:  # the cache is the database; if it is down, the log line below still records the failure
        log.warning("mail failure not recorded: cache unavailable")
    log.warning("outgoing mail failed: %s", reason)


def _note_success():
    try:
        cache.delete(FAILING_KEY)
    except Exception:  # a cache outage must not turn a sent email into an error
        log.warning("mail success not recorded: cache unavailable")


class EmailBackend(SMTPBackend):
    """Django's SMTP backend, recording whether each batch went out."""

    def send_messages(self, email_messages):
        messages = list(email_messages or [])
        try:
            sent = super().send_messages(messages)
        except Exception as e:
            _note_failure(type(e).__name__)
            raise
        if messages and (sent or 0) < len(messages):
            _note_failure(f"{len(messages) - (sent or 0)} of {len(messages)} not sent")
        elif messages:
            _note_success()
        return sent


def _error_signature(record):
    if record.exc_info and record.exc_info[1] is not None:
        exc = record.exc_info[1]
        tb = exc.__traceback__
        while tb and tb.tb_next:
            tb = tb.tb_next
        where = f"{tb.tb_frame.f_code.co_filename}:{tb.tb_lineno}" if tb else ""
        text = f"{type(exc).__qualname__}|{where}"
    else:
        text = f"{record.name}|{record.msg}"
    return hashlib.sha256(text.encode()).hexdigest()[:32]


class ThrottledAdminEmailHandler(AdminEmailHandler):
    """Django's error email, at most once an hour per distinct error and ERRORS_PER_DAY a day."""

    def emit(self, record):
        try:
            if not cache.add(f"mail:error:{_error_signature(record)}", 1, SAME_ERROR_EVERY):
                return
            day = f"mail:errors:{timezone.now():%Y-%m-%d}"
            cache.add(day, 0, 2 * 24 * 60 * 60)
            if cache.incr(day) > ERRORS_PER_DAY:
                return
        except Exception:  # noqa: S110 (cache down, often the same outage: send rather than stay silent)
            pass
        super().emit(record)


@require_safe
@never_cache
def mail_health(request):
    """Plain text for an uptime monitor: "mail ok", or "mail failing" with when and why."""
    failing = cache.get(FAILING_KEY)
    text = f"mail failing since {failing}\n" if failing else "mail ok\n"
    return HttpResponse(text, content_type="text/plain; charset=utf-8")
