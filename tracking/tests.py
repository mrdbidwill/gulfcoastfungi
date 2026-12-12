import csv
import io
import re
import unittest

from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from accounts.models import User
from audit.models import AuditEntry
from tracking import codes
from tracking.models import Plate, Specimen, StatusChange


class CodeReader(unittest.TestCase):
    def test_inaturalist(self):
        for raw, n in [
            ("312345678", 312345678),
            (" 12345 ", 12345),
            ("https://www.inaturalist.org/observations/312345678", 312345678),
            ("https://inaturalist.ca/observations/9/", 9),
            ("http://www.inaturalist.org/observations/312345678?tab=ids#activity", 312345678),
            ("www.inaturalist.org/observations/312345678", 312345678),
            ("https://www.iNaturalist.org/observations/312345678", 312345678),
        ]:
            self.assertEqual(codes.read(raw), codes.Code(codes.INAT, n), raw)

    def test_slip(self):
        for raw, slip in [
            ("AL26-00018", "AL26-00018"),
            (" al26-00018 ", "AL26-00018"),
            ("CM24-08839", "CM24-08839"),
            ("SOMA24-0123", "SOMA24-0123"),
            ("A-B-C-1", "A-B-C-1"),
        ]:
            self.assertEqual(codes.read(raw), codes.Code(codes.SLIP, slip), raw)

    def test_junk(self):
        for raw in (
            "",
            None,
            "   ",
            "abc",
            "1234",  # too short for an observation number
            "1234567890123456",  # too long
            "HELLO-WORLD",  # no digit
            "AL26",  # one part
            "A-B-C-D-1",  # five parts
            "AL26_00018",
            "AL26--00018",
            "https://evil.example/observations/312345678",
            "https://www.inaturalist.org/people/312345678",
            "https://www.inaturalist.org/observations/312345678/extra",
            "²³⁴⁵⁶",
            "X" * 27 + "-123",  # longer than 30
        ):
            self.assertIsNone(codes.read(raw), raw)


@override_settings(MFA_REQUIRED=False)
class Tracker(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)
        self.basic = User.objects.create_user("basic@example.org", "long-password-123")
        self.plate = Plate.objects.create(name="GCF-2026-01")

    def add(self, **k):
        d = {
            "slip_number": "",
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
        self.assertContains(self.client.get("/track/", {"inat": "99999"}), "is being tracked here")
        self.assertContains(self.client.get("/track/", {"inat": "abc"}), "Enter the observation number")
        self.assertContains(self.client.get("/track/", {"inat": "999"}), "Enter the observation number")  # too short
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

    def test_sequence_back_being_checked(self):
        """Will, 2026-12-12: the diagram's steps 3 to 5 get their own public step between shipped and posted."""
        self.client.force_login(self.admin)
        self.add(status="checking", plate=self.plate.pk, position="A1")
        sp = Specimen.objects.get(inat_id=312345678)
        self.assertEqual(sp.get_status_display(), "Sequence back; being checked")
        r = self.client.get("/track/", {"inat": "312345678"})
        body = r.content.decode()
        self.assertContains(r, "if MycoMap has not validated it automatically; then it is added")
        self.assertLess(body.index("<b>Shipped to the lab</b>"), body.index("<b>Sequence back; being checked</b>"))
        self.assertIn('<span class="mute">Result posted on iNaturalist</span>', body)

    def test_position_rules(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.add(position="A1").status_code, 200)  # position without plate -> form error
        self.assertEqual(self.add(plate=self.plate.pk, position="J5").status_code, 200)  # invalid position
        self.assertEqual(self.add(status="tubed").status_code, 200)  # tubed needs a plate
        self.add(plate=self.plate.pk, position="B2", status="tubed")
        r = self.add(inat_id="312345679", plate=self.plate.pk, position="B2", status="tubed")  # same tube twice
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Specimen.objects.count(), 1)

    def test_ship_plate_moves_tubed_specimens(self):
        self.client.force_login(self.admin)
        self.add(plate=self.plate.pk, position="A1", status="tubed")
        self.add(inat_id="312345679", plate=self.plate.pk, position="A2", status="tubed")
        self.client.post(f"/manage/plates/{self.plate.pk}/ship/")
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.status, "shipped")
        self.assertIsNotNone(self.plate.shipped_on)
        self.assertEqual(set(Specimen.objects.values_list("status", flat=True)), {"shipped"})
        self.assertEqual(StatusChange.objects.filter(status="shipped").count(), 2)
        self.assertContains(self.client.get("/track/", {"inat": "312345679"}), "6–8 weeks")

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


@override_settings(MFA_REQUIRED=False)
class SlipAndSearch(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)
        self.client.force_login(self.admin)

    def post(self, **k):
        d = {"slip_number": "", "inat_id": "", "submitter_name": "Pat", "status": "received"}
        d.update(k)
        return self.client.post("/manage/specimens/add/", d)

    def test_slip_unique_and_upper_case(self):
        self.post(slip_number=" al26-00018 ")
        self.assertEqual(Specimen.objects.get().slip_number, "AL26-00018")
        self.assertEqual(self.post(slip_number="AL26-00018").status_code, 200)  # refused: same slip
        self.assertEqual(Specimen.objects.count(), 1)
        Specimen.objects.create(submitter_name="A")
        Specimen.objects.create(submitter_name="B")  # blank slips do not clash
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Specimen.objects.create(submitter_name="C", slip_number="al26-00018")
        self.assertContains(self.post(slip_number="not a slip"), "as printed")

    def test_form_takes_a_scanned_link(self):
        self.post(slip_number="AL26-00019", inat_id="https://www.inaturalist.org/observations/312345678")
        self.assertEqual(Specimen.objects.get().inat_id, 312345678)
        self.assertContains(self.post(inat_id="AL26-00020"), "scan or paste the link")

    def test_form_has_slip_then_inat_first_and_scan_marker(self):
        body = self.client.get("/manage/specimens/add/").content.decode()
        self.assertIn("data-scan-form", body)
        self.assertIn("js/scan-fields.js", body)
        names = re.findall(r'name="(\w+)"', body.split("data-scan-form", 1)[1])
        self.assertEqual([n for n in names if n != "csrfmiddlewaretoken"][:2], ["slip_number", "inat_id"])
        self.assertContains(self.client.get("/manage/specimens/add/?slip_number=AL26-00021"), 'value="AL26-00021"')

    def test_search_by_slip_link_and_number(self):
        Specimen.objects.create(submitter_name="Found", slip_number="AL26-00018", inat_id=312345678)
        Specimen.objects.create(submitter_name="Other", slip_number="AL26-00019", inat_id=312345679)
        for q in ("al26-00018", "312345678", "https://www.inaturalist.org/observations/312345678", "Found"):
            r = self.client.get("/manage/specimens/", {"tab": "all", "q": q})
            self.assertContains(r, "Found", msg_prefix=q)
            self.assertNotContains(r, "Other", msg_prefix=q)


@override_settings(MFA_REQUIRED=False)
class ScanTubes(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)
        self.client.force_login(self.admin)
        self.plate = Plate.objects.create(name="GCF-2026-01")

    def specimen(self, slip, **k):
        k.setdefault("status", Specimen.Status.RECEIVED)
        sp = Specimen.objects.create(submitter_name="Pat", slip_number=slip, **k)
        StatusChange.objects.create(specimen=sp, status=sp.status)
        return sp

    def scan(self, code, plate=None):
        return self.client.post(f"/manage/plates/{(plate or self.plate).pk}/scan/", {"code": code}, follow=True)

    def url(self, plate=None):
        return f"/manage/plates/{(plate or self.plate).pk}/"

    def test_admin_only(self):
        self.client.logout()
        basic = User.objects.create_user("basic@example.org", "long-password-123")
        self.client.force_login(basic)
        for u in ("scan/", "verify/1/", "mycomap.csv"):
            self.assertEqual(self.client.get(self.url() + u).status_code, 403, u)
        self.assertEqual(self.client.post(self.url() + "scan/", {"code": "AL26-00001"}).status_code, 403)

    def test_order_h_to_a_then_next_strip(self):
        sps = [self.specimen(f"AL26-{i:05d}") for i in range(1, 11)]
        for sp in sps:
            self.scan(sp.slip_number)
        got = [Specimen.objects.get(pk=sp.pk).position for sp in sps]
        self.assertEqual(got, ["H1", "G1", "F1", "E1", "D1", "C1", "B1", "A1", "H2", "G2"])

    def test_order_a_to_h(self):
        self.plate.orientation = Plate.Orientation.A_TO_H
        self.plate.save()
        sps = [self.specimen(f"AL26-{i:05d}") for i in range(1, 10)]
        for sp in sps:
            self.scan(sp.slip_number)
        self.assertEqual(Specimen.objects.get(pk=sps[0].pk).position, "A1")
        self.assertEqual(Specimen.objects.get(pk=sps[7].pk).position, "H1")
        self.assertEqual(Specimen.objects.get(pk=sps[8].pk).position, "A2")

    def test_scan_screen_status_history_audit(self):
        sp = self.specimen("AL26-00018", inat_id=312345678)
        r = self.scan("https://www.inaturalist.org/observations/312345678")
        self.assertContains(r, "Fill tube")
        self.assertContains(r, "Strip 1, tube 1 from the left")
        self.assertContains(r, "AL26-00018")
        self.assertContains(r, "Next tube: G1")
        sp.refresh_from_db()
        self.assertEqual((sp.plate, sp.position, sp.status), (self.plate, "H1", "tubed"))
        self.assertEqual(list(sp.history.values_list("status", flat=True)), ["received", "tubed"])
        self.assertEqual(AuditEntry.objects.filter(action="plate.scan").count(), 1)
        self.assertIn("done=H1", r.redirect_chain[-1][0])  # POST, then redirect

    def test_where_names_strip_and_tube(self):
        for i in range(1, 15):
            self.scan(self.specimen(f"AL26-{i:05d}").slip_number)
        r = self.client.get(self.url() + "scan/?done=G4")
        self.assertNotContains(r, "Fill tube")  # G4 is empty: nothing to fill
        for i in range(15, 27):
            self.scan(self.specimen(f"AL26-{i:05d}").slip_number)
        r = self.client.get(self.url() + "scan/?done=G4")
        self.assertContains(r, "Strip 4, tube 2 from the left")

    def test_refusals_change_nothing(self):
        other = Plate.objects.create(name="Other")
        self.specimen("AL26-00001", plate=other, position="A1", status=Specimen.Status.TUBED)
        self.specimen("AL26-00002", status=Specimen.Status.ASKED)
        self.specimen("AL26-00003", practice=True)
        cases = [
            ("AL26-09999", "No specimen with slip number AL26-09999 is entered"),
            ("AL26-00001", "already in tube A1 of plate Other"),
            ("AL26-00002", "only “Specimen received” can go in a tube"),
            ("AL26-00003", "practice specimen: it can go only in a practice plate"),
            ("junk", "is not a slip number or an iNaturalist number"),
        ]
        for code, words in cases:
            r = self.scan(code)
            self.assertContains(r, words, msg_prefix=code)
            self.assertContains(r, "Nothing was changed.", msg_prefix=code)
        self.assertContains(self.scan("AL26-09999"), "/manage/specimens/add/?slip_number=AL26-09999")
        self.assertFalse(self.plate.specimens.exists())
        self.assertFalse(AuditEntry.objects.filter(action="plate.scan").exists())

    def test_real_specimen_refused_by_practice_plate(self):
        practice = Plate.objects.create(name="P", practice=True)
        self.specimen("AL26-00001")
        self.assertContains(self.scan("AL26-00001", practice), "real specimen: it cannot go in a practice plate")
        self.assertFalse(practice.specimens.exists())

    def test_skip_undo_and_full(self):
        a = self.specimen("AL26-00001")
        b = self.specimen("AL26-00002")
        self.scan(a.slip_number)
        self.client.post(self.url() + "scan/skip/")  # G1 left empty
        self.scan(b.slip_number)
        b.refresh_from_db()
        self.assertEqual(b.position, "F1")
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.skipped, ["G1"])
        self.assertContains(self.client.get(self.url()), "1 left empty")
        self.client.post(self.url() + "scan/undo/")  # takes b back out
        b.refresh_from_db()
        self.assertEqual((b.plate, b.position, b.status), (None, "", "received"))
        self.assertEqual(list(b.history.values_list("status", flat=True)), ["received", "tubed", "received"])
        self.client.post(self.url() + "scan/undo/")  # the skip
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.skipped, [])
        self.scan(b.slip_number)
        b.refresh_from_db()
        self.assertEqual(b.position, "G1")
        self.assertEqual(AuditEntry.objects.filter(action="plate.undo").count(), 2)
        self.plate.skipped = [p for p in self.plate.order() if p not in ("H1", "G1")]
        self.plate.save()
        c = self.specimen("AL26-00003")
        self.assertContains(self.scan(c.slip_number), "The plate is full")
        c.refresh_from_db()
        self.assertEqual(c.status, "received")

    def test_only_a_filling_plate_scans(self):
        self.plate.status = Plate.Status.SHIPPED
        self.plate.save()
        self.specimen("AL26-00001")
        r = self.scan("AL26-00001")
        self.assertContains(r, "only while a plate is filling")
        self.assertFalse(self.plate.specimens.exists())

    def test_orientation_locked_once_tubes_exist(self):
        self.scan(self.specimen("AL26-00001").slip_number)
        d = {"name": "GCF-2026-01", "mycomap_plate": "", "orientation": "AH", "status": "filling", "note": ""}
        self.client.post(self.url() + "edit/", d)
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.orientation, "HA")

    def fill_strip_one(self):
        sps = [self.specimen(f"AL26-{i:05d}") for i in range(1, 4)]
        for sp in sps:
            self.scan(sp.slip_number)
        return sps

    def verify(self, code):
        return self.client.post(self.url() + "verify/1/", {"code": code}, follow=True)

    def test_verify_match_mismatch_and_complete(self):
        a, b, c = self.fill_strip_one()  # H1, G1, F1
        self.verify(a.slip_number)
        r = self.verify(c.slip_number)
        self.assertContains(r, "Tube G1 should hold AL26-00002; you scanned AL26-00003, which is in tube F1")
        self.assertContains(r, "Scan the bag for tube")
        self.assertContains(r, ">G1<")  # did not advance
        self.verify(b.slip_number)
        r = self.verify(c.slip_number)
        self.assertContains(r, "Strip 1 is verified")
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.verified_strips, [1])
        self.assertTrue(AuditEntry.objects.filter(action="plate.verify").exists())
        self.assertContains(self.client.get(self.url()), "strip 1 verified")

    def test_change_clears_the_mark(self):
        a, b, c = self.fill_strip_one()
        for sp in (a, b, c):
            self.verify(sp.slip_number)
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.verified_strips, [1])
        self.scan(self.specimen("AL26-00004").slip_number)  # E1: strip 1 changes
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.verified_strips, [])
        self.assertContains(self.client.get(self.url()), "Not verified yet: strip 1.")
        self.plate.verified_strips = [1]
        self.plate.save()
        d = {
            "slip_number": "AL26-00001",
            "inat_id": "",
            "submitter_name": "Pat",
            "submitter_email": "",
            "status": "tubed",
            "plate": self.plate.pk,
            "position": "A1",
            "received_on": "",
            "public_note": "",
            "note": "",
        }
        self.client.post(f"/manage/specimens/{a.pk}/edit/", d)  # position edited in the specimen form
        self.plate.refresh_from_db()
        self.assertEqual(self.plate.verified_strips, [])

    def test_mycomap_csv(self):
        self.specimen("AL26-00018", inat_id=312345678)
        self.specimen("AL26-00019")
        self.scan("AL26-00018")
        self.scan("AL26-00019")
        r = self.client.get(self.url() + "mycomap.csv")
        self.assertIn('filename="GCF-2026-01_for_MycoMap.csv"', r["Content-Disposition"])
        rows = list(csv.reader(io.StringIO(r.content.decode())))
        self.assertEqual(rows[0], ["Order", "Tube", "Voucher #", "Platform", "Observation Number"])
        self.assertEqual(rows[1], ["1", "H01", "AL26-00018", "iNaturalist", "312345678"])
        self.assertEqual(rows[2], ["2", "G01", "AL26-00019", "", ""])
        practice = Plate.objects.create(name="Rehearsal 1", practice=True)
        r = self.client.get(self.url(practice) + "mycomap.csv")
        self.assertIn('filename="PRACTICE_Rehearsal_1_for_MycoMap.csv"', r["Content-Disposition"])

    def test_manage_pages_have_no_inline_style_or_script(self):
        self.fill_strip_one()
        for u in ("", "scan/", "scan/?done=H1", "verify/1/", "edit/"):
            body = self.client.get(self.url() + u).content.decode()
            self.assertNotIn("style=", body, u)
            self.assertNotIn("<style", body, u)
            self.assertIsNone(re.search(r"\son[a-z]+=", body), u)
            for attrs in re.findall(r"<script([^>]*)>", body):
                self.assertIn("src=", attrs, u)
        for u in ("/manage/specimens/add/", "/manage/specimens/?tab=practice", "/manage/plates/add/"):
            body = self.client.get(u).content.decode()
            self.assertNotIn("style=", body, u)


@override_settings(MFA_REQUIRED=False)
class PracticeAndTrack(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)

    def test_slip_lookup_never_reads_trailing_digits(self):
        Specimen.objects.create(submitter_name="Eighteen", inat_id=18, status="received")
        Specimen.objects.create(submitter_name="Pat", slip_number="AL26-00018", status="received")
        r = self.client.get("/track/", {"inat": "AL26-00018"})
        self.assertContains(r, "Field slip AL26-00018")
        self.assertNotContains(r, "observations/18")
        r = self.client.get("/track/", {"inat": "al26-00019"})
        self.assertContains(r, "No specimen with field slip number AL26-00019 is being tracked here")

    def test_practice_never_public(self):
        Specimen.objects.create(
            submitter_name="P", slip_number="TEST26-00001", inat_id=312345678, practice=True, status="received"
        )
        for q in ("TEST26-00001", "312345678"):
            self.assertContains(self.client.get("/track/", {"inat": q}), "is being tracked here", msg_prefix=q)

    def test_practice_set_on_add_forms_and_never_mixed(self):
        self.client.force_login(self.admin)
        self.client.post(
            "/manage/plates/add/", {"name": "Rehearsal", "orientation": "HA", "status": "filling", "practice": "on"}
        )
        plate = Plate.objects.get()
        self.assertTrue(plate.practice)
        d = {
            "slip_number": "TEST26-00001",
            "inat_id": "",
            "submitter_name": "Will",
            "status": "tubed",
            "plate": plate.pk,
            "position": "H1",
        }
        self.assertContains(self.client.post("/manage/specimens/add/", d), "real specimen: it cannot go")
        self.client.post("/manage/specimens/add/", {**d, "practice": "on"})
        sp = Specimen.objects.get()
        self.assertTrue(sp.practice)
        r = self.client.get("/manage/specimens/?tab=practice")
        self.assertContains(r, "TEST26-00001")
        self.assertNotContains(self.client.get("/manage/specimens/?tab=all"), "TEST26-00001")

    def test_told_where_to_send_it(self):
        self.assertContains(self.client.get("/track/"), "Told where to send it:</b> we have told you where to send it")
        self.assertNotContains(self.client.get("/track/"), "Invited")
