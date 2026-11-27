from django.contrib.admin.sites import site
from django.test import RequestFactory, TestCase

from audit.admin import AuditAdmin
from audit.models import AuditEntry, client_ip, log


class ClientAddress(TestCase):
    def test_last_forwarded_entry_is_used(self):
        """nginx appends the real address last; a visitor can put anything before it."""
        r = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9", REMOTE_ADDR="172.20.0.1")
        self.assertEqual(client_ip(r), "203.0.113.9")

    def test_without_proxy(self):
        self.assertEqual(client_ip(RequestFactory().get("/", REMOTE_ADDR="198.51.100.7")), "198.51.100.7")

    def test_log_records_anonymous_actor_as_none(self):
        from django.contrib.auth.models import AnonymousUser

        r = RequestFactory().get("/", REMOTE_ADDR="198.51.100.7")
        r.user = AnonymousUser()
        e = log(r, "test.action", detail_key=1)
        self.assertIsNone(e.actor)
        self.assertEqual(e.ip, "198.51.100.7")
        self.assertEqual(e.detail, {"detail_key": 1})


class ReadOnlyAdmin(TestCase):
    def test_entries_cannot_be_added_changed_or_deleted(self):
        a = AuditAdmin(AuditEntry, site)
        r = RequestFactory().get("/")
        self.assertFalse(a.has_add_permission(r))
        self.assertFalse(a.has_change_permission(r))
        self.assertFalse(a.has_delete_permission(r))
