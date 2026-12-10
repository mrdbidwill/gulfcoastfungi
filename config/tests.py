import logging
import smtplib
import sys
from unittest import mock

from django.core.cache import cache
from django.core.mail import EmailMessage
from django.core.mail.backends.smtp import EmailBackend as SMTPBackend
from django.test import TestCase
from django.utils.log import AdminEmailHandler

from config import mail


def _record():
    try:
        raise ValueError("boom")
    except ValueError:
        exc_info = sys.exc_info()
    return logging.LogRecord("django.request", logging.ERROR, __file__, 1, "Internal Server Error", None, exc_info)


class MailHealth(TestCase):
    def setUp(self):
        cache.clear()
        self.message = EmailMessage("subject", "body", "from@example.com", ["to@example.com"])

    def status(self):
        response = self.client.get("/health/mail/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        self.assertIn("no-cache", response["Cache-Control"])
        return response.content.decode()

    def test_ok_when_nothing_has_failed(self):
        self.assertEqual(self.status(), "mail ok\n")

    def test_refused_send_shows_failing_until_a_send_succeeds(self):
        backend = mail.EmailBackend(fail_silently=False)
        refused = smtplib.SMTPDataError(550, b"daily_quota_exceeded")
        with mock.patch.object(SMTPBackend, "send_messages", side_effect=refused), self.assertRaises(type(refused)):
            backend.send_messages([self.message])
        self.assertTrue(self.status().startswith("mail failing since "))
        self.assertIn("SMTPDataError", self.status())
        with mock.patch.object(SMTPBackend, "send_messages", return_value=1):
            backend.send_messages([self.message])
        self.assertEqual(self.status(), "mail ok\n")

    def test_silent_failure_counts(self):
        """Error emails are sent with fail_silently: the backend then reports fewer sent, not an exception."""
        with mock.patch.object(SMTPBackend, "send_messages", return_value=0):
            mail.EmailBackend(fail_silently=True).send_messages([self.message])
        self.assertIn("1 of 1 not sent", self.status())

    def test_the_site_uses_the_recording_backend_outside_tests(self):
        from config import settings

        self.assertEqual(settings.EMAIL_BACKEND, "config.mail.EmailBackend")


class ErrorEmailCap(TestCase):
    def setUp(self):
        cache.clear()
        self.handler = mail.ThrottledAdminEmailHandler()

    def test_same_error_once_an_hour(self):
        with mock.patch.object(AdminEmailHandler, "emit") as sent:
            for _ in range(5):
                self.handler.emit(_record())
        self.assertEqual(sent.call_count, 1)

    def test_at_most_ten_a_day(self):
        records = [
            logging.LogRecord("django.request", logging.ERROR, __file__, 1, f"error {n}", None, None) for n in range(15)
        ]
        with mock.patch.object(AdminEmailHandler, "emit") as sent:
            for r in records:
                self.handler.emit(r)
        self.assertEqual(sent.call_count, mail.ERRORS_PER_DAY)

    def test_django_errors_go_through_the_capped_handler(self):
        handlers = [type(h) for h in logging.getLogger("django").handlers]
        self.assertIn(mail.ThrottledAdminEmailHandler, handlers)
        self.assertNotIn(AdminEmailHandler, handlers)
