from django.test import TestCase, override_settings

from accounts.models import User
from audit.models import AuditEntry
from tracking.models import Plate, Specimen, StatusChange


@override_settings(MFA_REQUIRED=False)
class Tracker(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)
        self.basic = User.objects.create_user("basic@example.org", "long-password-123")
        self.plate = Plate.objects.create(name="GCF-2026-01")

    def add(self, **k):
        d = {
            "inat_id": "312345678",
            "submitter_name": "Pat Collector",
            "submitter_email": "pat@example.org",
            "status": "received",
            "plate": "",
            "position": "",
            "received_on": "",
            "public_note": "",
            "note": "secret note",
        }
        d.update(k)
        return self.client.post("/manage/specimens/add/", d)

    def test_manage_is_admin_only(self):
        self.assertEqual(self.client.get("/manage/specimens/").status_code, 302)  # anonymous -> login
        self.client.force_login(self.basic)
        for url in (
            "/manage/specimens/",
            "/manage/plates/",
            "/manage/specimens/add/",
            f"/manage/plates/{self.plate.pk}/",
        ):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_add_logs_status_and_audit(self):
        self.client.force_login(self.admin)
        self.add()
        sp = Specimen.objects.get(inat_id=312345678)
        self.assertEqual(list(sp.history.values_list("status", flat=True)), ["received"])
        self.assertTrue(AuditEntry.objects.filter(action="specimen.create").exists())

    def test_public_lookup_shows_status_never_private_fields(self):
        self.client.force_login(self.admin)
        self.add(plate=self.plate.pk, position="a1", status="tubed", public_note="Tissue sampled.")
        self.client.logout()
        r = self.client.get("/track/", {"inat": "https://www.inaturalist.org/observations/312345678"})
        self.assertContains(r, "In a plate")
        self.assertContains(r, "Tissue sampled.")
        for private in ("Pat Collector", "pat@example.org", "secret note"):
            self.assertNotContains(r, private)
        self.assertEqual(Specimen.objects.get().position, "A1")

    def test_lookup_unknown_and_bad_input(self):
        self.assertContains(self.client.get("/track/", {"inat": "999"}), "is being tracked here")
        self.assertContains(self.client.get("/track/", {"inat": "abc"}), "Enter the number")
        self.assertEqual(self.client.get("/track/", {"inat": "\u00b2"}).status_code, 200)  # superscript digit: no crash
        self.assertNotContains(self.client.get("/track/", {"utm_source": "x"}), "This field is required")
        self.assertContains(
            self.client.get("/track/", {"inat": "https://www.inaturalist.org/observations/999#activity"}),
            "observation number 999",
        )

    def test_email_stage_stays_private(self):
        self.client.force_login(self.admin)
        self.add(status="asked")
        self.client.logout()
        self.assertContains(self.client.get("/track/", {"inat": "312345678"}), "is being tracked here")

    def test_entered_at_received_shows_earlier_steps_done(self):
        self.client.force_login(self.admin)
        self.add()
        r = self.client.get("/track/", {"inat": "312345678"})
        self.assertContains(r, "Date not recorded")
        self.assertContains(r, "current step")

    def test_position_rules(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.add(position="A1").status_code, 200)  # position without plate -> form error
        self.assertEqual(self.add(plate=self.plate.pk, position="J5").status_code, 200)  # invalid position
        self.assertEqual(self.add(status="tubed").status_code, 200)  # tubed needs a plate
        self.add(plate=self.plate.pk, position="B2", status="tubed")
        r = self.add(inat_id="2", plate=self.plate.pk, position="B2", status="tubed")  # same tube twice
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Specimen.objects.count(), 1)

    def test_ship_plate_moves_tubed_specimens(self):
        self.client.force_login(self.admin)
        self.add(plate=self.plate.pk, position="A1", status="tubed")
        self.add(inat_id="2", plate=self.plate.pk, position="A2", status="tubed")
        self.client.post(f"/manage/plates/{self.plate.pk}/ship/")
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.status, "shipped")
        self.assertIsNotNone(self.plate.shipped_on)
        self.assertEqual(set(Specimen.objects.values_list("status", flat=True)), {"shipped"})
        self.assertEqual(StatusChange.objects.filter(status="shipped").count(), 2)
        self.assertContains(self.client.get("/track/", {"inat": "2"}), "6–8 weeks")

    def test_edit_status_change_recorded(self):
        self.client.force_login(self.admin)
        self.add()
        sp = Specimen.objects.get()
        d = {
            "inat_id": "312345678",
            "submitter_name": "Pat Collector",
            "submitter_email": "",
            "status": "posted",
            "plate": self.plate.pk,
            "position": "C3",
            "received_on": "",
            "public_note": "",
            "note": "",
        }
        self.client.post(f"/manage/specimens/{sp.pk}/edit/", d)
        self.assertEqual(list(sp.history.values_list("status", flat=True)), ["received", "posted"])
        self.assertContains(self.client.get(f"/manage/plates/{self.plate.pk}/"), "312345678")


@override_settings(MFA_REQUIRED=False)
class SafeNext(TestCase):
    def test_edit_never_redirects_off_site(self):
        admin = User.objects.create_user("a2@example.org", "long-password-123", role=User.Role.ADMIN)
        sp = Specimen.objects.create(submitter_name="X", status="received")
        self.client.force_login(admin)
        d = {
            "inat_id": "",
            "submitter_name": "X",
            "submitter_email": "",
            "status": "received",
            "plate": "",
            "position": "",
            "received_on": "",
            "public_note": "",
            "note": "",
        }
        r = self.client.post(f"/manage/specimens/{sp.pk}/edit/?next=https://evil.example/", d)
        self.assertEqual(r["Location"], "/manage/specimens/")
        r = self.client.post(f"/manage/specimens/{sp.pk}/edit/?next=/manage/plates/", d)
        self.assertEqual(r["Location"], "/manage/plates/")
