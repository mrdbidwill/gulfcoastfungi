from django.test import TestCase, override_settings

from accounts.models import Group, Membership, User
from audit.models import AuditEntry


@override_settings(MFA_REQUIRED=False)
class People(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner@example.org", "long-password-123")
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)
        self.group = Group.objects.create(name="Club", slug="club")

    def form(self, **k):
        d = {
            "email": "new@example.org",
            "display_name": "New",
            "phone": "",
            "inat_login": "",
            "role": "basic",
            "is_active": "on",
            "planner_of": [self.group.pk],
        }
        d.update(k)
        return d

    def test_add_person_gives_one_time_password_and_planner_role(self):
        self.client.force_login(self.admin)
        r = self.client.post("/manage/people/add/", self.form(), follow=True)
        self.assertContains(r, "Temporary password (shown once)")
        u = User.objects.get(email="new@example.org")
        self.assertTrue(u.must_change_password)
        self.assertEqual(u.created_by, self.admin)
        self.assertTrue(Membership.objects.filter(user=u, group=self.group, role=Membership.Role.PLANNER).exists())
        self.assertTrue(AuditEntry.objects.filter(action="user.create", target_id=str(u.pk)).exists())

    def test_role_change_is_audited(self):
        u = User.objects.create_user("b@example.org", "long-password-123")
        self.client.force_login(self.admin)
        self.client.post(f"/manage/people/{u.pk}/", self.form(email="b@example.org", role="admin", planner_of=[]))
        u.refresh_from_db()
        self.assertEqual(u.role, "admin")
        entry = AuditEntry.objects.get(action="role.change")
        self.assertEqual((entry.detail["before"]["role"], entry.detail["after"]["role"]), ("basic", "admin"))

    def test_admin_cannot_make_an_owner_or_change_own_role(self):
        self.client.force_login(self.admin)
        r = self.client.post("/manage/people/add/", self.form(role="owner"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email="new@example.org").exists())
        r = self.client.post(f"/manage/people/{self.admin.pk}/", self.form(email="admin@example.org", role="basic"))
        self.assertContains(r, "You cannot change your own role.")

    def test_people_pages_are_admin_only(self):
        basic = User.objects.create_user("c@example.org", "long-password-123")
        self.client.force_login(basic)
        for url in ("/manage/people/", "/manage/people/add/", f"/manage/people/{self.admin.pk}/"):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_superuser_is_owner(self):
        self.assertEqual(self.owner.role, User.Role.OWNER)
        self.assertTrue(self.owner.is_admin)


class Login(TestCase):
    def test_login_is_logged(self):
        User.objects.create_user("d@example.org", "long-password-123")
        self.client.post("/accounts/login/", {"login": "d@example.org", "password": "long-password-123"})
        self.assertTrue(AuditEntry.objects.filter(action="login").exists())
