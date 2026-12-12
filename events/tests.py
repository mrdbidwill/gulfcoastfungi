from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import Group, Membership, User
from audit.models import AuditEntry
from events.models import Event


@override_settings(MFA_REQUIRED=False)
class RolesAndEvents(TestCase):
    def setUp(self):
        self.bchm = Group.objects.create(
            name="Baldwin County Heritage Museum", slug="bchm", contact_email="bchm@example.org", trusted=True
        )
        self.other = Group.objects.create(name="Other Club", slug="other", trusted=True)
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)
        self.planner = User.objects.create_user("planner@example.org", "long-password-123", display_name="Planner")
        Membership.objects.create(user=self.planner, group=self.bchm, role=Membership.Role.PLANNER)
        self.basic = User.objects.create_user("basic@example.org", "long-password-123")
        t = timezone.now() + timedelta(days=7)
        self.ev_other = Event.objects.create(
            group=self.other,
            title="Other foray",
            starts_at=t,
            ends_at=t + timedelta(hours=3),
            where="Somewhere",
            published=True,
        )
        self.ev_bchm = Event.objects.create(
            group=self.bchm,
            title="Weeks Bay foray",
            starts_at=t,
            ends_at=t + timedelta(hours=3),
            where="Weeks Bay",
            published=True,
        )

    def form(self, **k):
        t = timezone.now() + timedelta(days=10)
        d = {
            "group": self.bchm.pk,
            "title": "Drying day",
            "starts_at": t.strftime("%Y-%m-%dT%H:%M"),
            "ends_at": (t + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
            "where": "Museum",
            "published": "on",
        }
        d.update(k)
        return d

    def test_public_list_hides_drafts_and_deleted(self):
        Event.objects.create(
            group=self.bchm,
            title="Draft",
            starts_at=timezone.now() + timedelta(days=1),
            ends_at=timezone.now() + timedelta(days=1, hours=1),
            where="x",
            published=False,
        )
        r = self.client.get("/events/")
        self.assertContains(r, "Weeks Bay foray")
        self.assertNotContains(r, "Draft")

    def test_planner_sees_only_own_group(self):
        self.client.force_login(self.planner)
        r = self.client.get("/manage/")
        self.assertContains(r, "Weeks Bay foray")
        self.assertNotContains(r, "Other foray")

    def test_planner_cannot_edit_other_group(self):
        self.client.force_login(self.planner)
        self.assertEqual(self.client.get(f"/manage/events/{self.ev_other.pk}/edit/").status_code, 403)
        r = self.client.post("/manage/events/add/", self.form(group=self.other.pk))
        self.assertEqual(r.status_code, 200)  # form re-rendered: group not in the planner's choices
        self.assertFalse(Event.objects.filter(title="Drying day").exists())

    def test_planner_add_edit_delete_audited(self):
        self.client.force_login(self.planner)
        self.client.post("/manage/events/add/", self.form())
        ev = Event.objects.get(title="Drying day")
        self.assertEqual(ev.created_by, self.planner)
        self.client.post(f"/manage/events/{ev.pk}/edit/", self.form(title="Drying and labeling day"))
        ev.refresh_from_db()
        self.assertEqual(ev.title, "Drying and labeling day")
        self.client.post(f"/manage/events/{ev.pk}/delete/")
        ev.refresh_from_db()
        self.assertTrue(ev.is_deleted)
        self.assertFalse(Event.objects.public().filter(pk=ev.pk).exists())
        actions = list(AuditEntry.objects.filter(target_id=str(ev.pk)).order_by("at").values_list("action", flat=True))
        self.assertEqual(actions, ["event.create", "event.update", "event.delete"])
        self.assertIn("title", AuditEntry.objects.get(action="event.update").detail["changed"])

    def test_only_admin_restores(self):
        self.ev_bchm.deleted_at = timezone.now()
        self.ev_bchm.save()
        self.client.force_login(self.planner)
        self.assertEqual(self.client.post(f"/manage/events/{self.ev_bchm.pk}/restore/").status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(f"/manage/events/{self.ev_bchm.pk}/restore/")
        self.ev_bchm.refresh_from_db()
        self.assertFalse(self.ev_bchm.is_deleted)

    def test_admin_sees_all_and_people(self):
        self.client.force_login(self.admin)
        r = self.client.get("/manage/")
        self.assertContains(r, "Other foray")
        self.assertContains(r, "Weeks Bay foray")
        self.assertEqual(self.client.get("/manage/people/").status_code, 200)
        self.client.force_login(self.planner)
        self.assertEqual(self.client.get("/manage/people/").status_code, 403)

    def test_basic_user_has_no_manage(self):
        self.client.force_login(self.basic)
        self.assertContains(self.client.get("/manage/"), "no group has made you an event planner")

    def test_end_before_start_rejected(self):
        self.client.force_login(self.planner)
        t = timezone.now() + timedelta(days=10)
        r = self.client.post(
            "/manage/events/add/", self.form(ends_at=(t - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"))
        )
        self.assertContains(r, "end time is before the start time")

    def test_signup_closed(self):
        self.assertEqual(self.client.get("/accounts/signup/").status_code, 200)
        self.assertContains(self.client.get("/accounts/signup/"), "Sign-up is closed", status_code=200)

    def test_sign_in_page_does_not_send_people_to_sign_up(self):
        """Sign-up is closed, so the sign-in page offers no sign-up link; it says who has accounts instead."""
        body = self.client.get("/accounts/login/").content.decode()
        self.assertNotIn("/accounts/signup/", body)
        self.assertIn("You do not need one to send a specimen or to track it", body)


NEW_PASSWORD = "weeks-bay-foray-2026"  # gitleaks:allow (a test password, not a secret)


@override_settings(MFA_REQUIRED=False)
class FirstLogin(TestCase):
    def test_forced_password_change_then_cleared(self):
        u = User.objects.create_user("new@example.org", "Sam", must_change_password=True)
        self.client.force_login(u)
        r = self.client.get("/manage/")
        self.assertRedirects(r, "/accounts/password/change/", fetch_redirect_response=False)
        r = self.client.post(
            "/accounts/password/change/", {"oldpassword": "Sam", "password1": "Sam", "password2": "Sam"}
        )
        self.assertEqual(r.status_code, 200)  # 'Sam' rejected as the new password (too short, similar to name)
        u.refresh_from_db()
        self.assertTrue(u.must_change_password)
        r = self.client.post(
            "/accounts/password/change/",
            {"oldpassword": "Sam", "password1": NEW_PASSWORD, "password2": NEW_PASSWORD},
        )
        u.refresh_from_db()
        self.assertFalse(u.must_change_password)
        self.assertTrue(AuditEntry.objects.filter(action="password.changed", target_id=str(u.pk)).exists())
        self.assertEqual(self.client.get("/manage/").status_code, 200)


@override_settings(MFA_REQUIRED=True)
class MfaGate(TestCase):
    def test_manage_requires_second_factor(self):
        u = User.objects.create_user("mfa@example.org", "long-password-123", role=User.Role.ADMIN)
        self.client.force_login(u)
        self.assertRedirects(self.client.get("/manage/"), "/accounts/2fa/totp/activate/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/events/").status_code, 200)  # public pages unaffected


class MfaOptionalForPlanners(TestCase):
    def test_planner_not_required(self):
        from accounts.models import Group, Membership

        g = Group.objects.create(name="G", slug="g")
        u = User.objects.create_user("planner@example.org", "long-password-123")
        Membership.objects.create(user=u, group=g, role=Membership.Role.PLANNER)
        self.client.force_login(u)
        self.assertEqual(self.client.get("/manage/").status_code, 200)


@override_settings(MFA_REQUIRED=False)
class Guardrails(TestCase):
    def setUp(self):
        from accounts.models import Group, Membership

        self.g = Group.objects.create(name="New Club", slug="new")  # not trusted
        self.u = User.objects.create_user("new@example.org", "long-password-123")
        Membership.objects.create(user=self.u, group=self.g, role=Membership.Role.PLANNER)
        self.admin = User.objects.create_user("adm@example.org", "long-password-123", role=User.Role.ADMIN)
        self.client.force_login(self.u)

    def form(self, **k):
        t = timezone.now() + timedelta(days=10)
        d = {
            "group": self.g.pk,
            "title": "Zebra walk",
            "starts_at": t.strftime("%Y-%m-%dT%H:%M"),
            "ends_at": (t + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
            "where": "Park",
            "published": "on",
        }
        d.update(k)
        return d

    def test_untrusted_group_is_held_and_admin_sees_pending(self):
        r = self.client.post("/manage/events/add/", self.form(), follow=True)
        self.assertContains(r, "held for review")
        ev = Event.objects.get(title="Zebra walk")
        self.assertFalse(ev.published)
        self.assertNotContains(self.client.get("/events/"), "Zebra walk")
        self.client.force_login(self.admin)
        self.assertContains(self.client.get("/manage/?tab=pending"), "Zebra walk")
        self.g.trusted = True
        self.g.save()
        self.client.force_login(self.u)
        self.client.post("/manage/events/add/", self.form(title="Foray two"))
        self.assertTrue(Event.objects.get(title="Foray two").published)

    def test_weekly_and_upcoming_limits(self):
        self.g.trusted = True
        self.g.save()
        for i in range(5):
            self.client.post("/manage/events/add/", self.form(title=f"E{i}"))
        r = self.client.post("/manage/events/add/", self.form(title="E6"))
        self.assertContains(r, "events this week")
        self.assertEqual(Event.objects.filter(group=self.g).count(), 5)

    def test_description_limit(self):
        r = self.client.post("/manage/events/add/", self.form(description="x" * 1600))
        self.assertContains(r, "under 1500 characters")


class SignInPlacesAndDates(TestCase):
    """Sign-in is in the footer and on the Events page, not the main menu; event dates are US style."""

    def setUp(self):
        self.g = Group.objects.create(name="Gulf Coast Fungi", slug="gcf", trusted=True)
        tz = timezone.get_current_timezone()
        self.blitz = Event.objects.create(
            group=self.g,
            title="Winter Online MycoBlitz 2027",
            starts_at=timezone.datetime(2027, 1, 1, 0, 0, tzinfo=tz),
            ends_at=timezone.datetime(2027, 1, 17, 23, 59, tzinfo=tz),
            where="Gulf Coast",
            published=True,
        )

    def test_main_menu_has_no_sign_in_but_the_footer_does(self):
        body = self.client.get("/").content.decode()
        nav = body.split('<nav aria-label="Main">', 1)[1].split("</nav>", 1)[0]
        self.assertNotIn("/accounts/login/", nav)
        self.assertIn("Sign in (event planners)", body.split('<footer class="site-foot">', 1)[1])

    def test_events_page_invites_planners_to_sign_in(self):
        self.assertContains(self.client.get("/events/"), "to add or edit your events")

    def test_multi_day_event_shows_both_dates(self):
        body = self.client.get("/events/").content.decode()
        self.assertIn("Fri, Jan 1 to Sun, Jan 17", body)
        self.assertIn("Friday, January 1, 2027 to Sunday, January 17, 2027", body)
        detail = self.client.get(f"/events/{self.blitz.pk}/").content.decode()
        self.assertIn("Friday, January 1, 2027 to Sunday, January 17, 2027", detail)

    def test_timed_event_names_the_time_zone_and_detail_description_has_the_range(self):
        tz = timezone.get_current_timezone()
        foray = Event.objects.create(
            group=self.g,
            title="Foray",
            starts_at=timezone.datetime(2027, 2, 6, 8, 0, tzinfo=tz),
            ends_at=timezone.datetime(2027, 2, 6, 11, 0, tzinfo=tz),
            where="Weeks Bay.",
            description="Line one.\n\nLine two.",
            published=True,
        )
        body = self.client.get(f"/events/{foray.pk}/").content.decode()
        self.assertIn("Saturday, February 6, 2027, 8:00 a.m.–11:00 a.m. (Central Time)", body)
        self.assertIn("<p>Line one.</p>", body)
        blitz = self.client.get(f"/events/{self.blitz.pk}/").content.decode()
        self.assertIn(
            '<meta name="description" content="Winter Online MycoBlitz 2027: January 1, 2027 to January 17, 2027. '
            'Posted by Gulf Coast Fungi.">',
            blitz,
        )
