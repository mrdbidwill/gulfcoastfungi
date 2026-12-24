import io
from unittest import mock

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image as Pillow
from PIL.PngImagePlugin import PngInfo

from accounts.models import User
from audit.models import AuditEntry

from .models import Image, Part, Photo, ProblemReport, Question, Section, Step, Tool, Version, Video
from .views import mark_enlargeable

State = Version.State


def photo_file(size=(2400, 1200), name="p.jpg", kind="JPEG", **save):
    out = io.BytesIO()
    Pillow.new("RGB", size, "green").save(out, kind, **save)
    return SimpleUploadedFile(name, out.getvalue(), content_type="image/jpeg")


@override_settings(MFA_REQUIRED=False)
class Base(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin@example.org", "long-password-123", role=User.Role.ADMIN)
        self.maker = User.objects.create_user(
            "maker@example.org", "long-password-123", display_name="Maker", tool_creator=True
        )
        self.other = User.objects.create_user("other@example.org", "long-password-123", tool_creator=True)
        self.basic = User.objects.create_user("basic@example.org", "long-password-123")
        self.tool = Tool.objects.create(slug="lamp", name="Lamp", creator_name="Maker M.", owner=self.maker)
        self.v = Version.objects.create(tool=self.tool, license="cc-by", tagline="Light from below")
        self.steps = []
        for title in ("Cut", "Drill", "Solder"):
            step = Step.objects.create(version=self.v, title=title)
            step.place(99)
            self.steps.append(step)

    def act(self, action, user, version=None, **data):
        version = version or self.v
        if action == "publish":
            data = {"stamp": Version.objects.get(pk=version.pk).stamp()} | data
        self.client.force_login(user)
        return self.client.post(f"/manage/guides/version/{version.pk}/{action}/", data)

    def publish(self, version=None):
        self.assertEqual(self.act("publish", self.admin, version).status_code, 302)
        (version or self.v).refresh_from_db()
        self.assertEqual((version or self.v).state, State.PUBLISHED)

    def titles(self, version=None):
        return list((version or self.v).steps.values_list("title", flat=True))


class Public(Base):
    def test_nothing_public_until_published(self):
        for url in ("/guides/", "/guides/lamp/", "/guides/lamp/v/1.0/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertNotContains(self.client.get("/"), 'href="/guides/"')
        self.assertNotContains(self.client.get("/sitemap.xml"), "/guides/")
        self.publish()
        self.client.logout()
        self.assertContains(self.client.get("/"), '<a href="/guides/">Guides</a>')
        self.assertContains(self.client.get("/guides/"), "Light from below")
        self.assertContains(self.client.get("/guides/lamp/"), "CC BY 4.0")
        self.assertContains(self.client.get("/sitemap.xml"), "/guides/lamp/")

    def test_old_tools_addresses_go_to_guides(self):
        for old, new in (
            ("/tools/", "/guides/"),
            ("/tools/lamp/v/1.0/", "/guides/lamp/v/1.0/"),
            (f"/tools/preview/{self.tool.preview_token}/", f"/guides/preview/{self.tool.preview_token}/"),
            ("/manage/tools/3/?x=1", "/manage/guides/3/?x=1"),
        ):
            r = self.client.get(old)
            self.assertEqual((r.status_code, r["Location"]), (301, new), old)

    def test_preview_link_shows_the_draft_and_is_not_indexed(self):
        r = self.client.get(f"/guides/preview/{self.tool.preview_token}/")
        self.assertContains(r, "Private preview")
        self.assertContains(r, '<meta name="robots" content="noindex">')
        self.assertEqual(r["Referrer-Policy"], "no-referrer")
        self.assertEqual(self.client.get("/guides/preview/guess/").status_code, 404)

    def test_parts_table_leaves_out_unused_columns(self):
        Part.objects.create(version=self.v, name="LED", comment="5 mm")
        r = self.client.get(f"/guides/preview/{self.tool.preview_token}/")
        self.assertContains(r, '<th scope="col">Comment</th>')
        self.assertNotContains(r, '<th scope="col">Quantity</th>')

    def test_hidden_tool_is_off_the_site(self):
        image = Image.objects.create(width=1, height=1, data=b"x")
        Photo.objects.create(version=self.v, image=image, alt="Lamp")
        self.publish()
        self.client.logout()
        self.assertEqual(self.client.get(image.get_absolute_url()).status_code, 200)
        Tool.objects.update(hidden=True)
        self.tool.refresh_from_db()
        preview = f"/guides/preview/{self.tool.preview_token}/"
        for url in ("/guides/", "/guides/lamp/", "/guides/lamp/v/1.0/", preview, image.get_absolute_url()):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.client.force_login(self.maker)
        self.assertEqual(self.client.get(image.get_absolute_url()).status_code, 200)

    def test_preview_link_stops_when_published_or_renewed(self):
        old = self.tool.preview_token
        self.publish()
        self.tool.refresh_from_db()
        newer = self.tool.preview_token
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(f"/manage/guides/{self.tool.pk}/new-link/").status_code, 403)
        self.client.force_login(self.maker)
        self.client.post(f"/manage/guides/{self.tool.pk}/new-link/")
        self.tool.refresh_from_db()
        for token, status in ((old, 404), (newer, 404), (self.tool.preview_token, 200)):
            self.assertEqual(self.client.get(f"/guides/preview/{token}/").status_code, status)

    def test_edit_button_only_for_those_who_may_edit(self):
        url = f"/guides/preview/{self.tool.preview_token}/"
        self.assertNotContains(self.client.get(url), "Edit this page")
        for user, count in ((self.maker, 1), (self.admin, 1), (self.other, 0), (self.basic, 0)):
            self.client.force_login(user)
            self.assertContains(self.client.get(url), "Edit this page", count=count)

    def test_faq(self):
        Question.objects.create(version=self.v, question="Why light it?", answer="To see the sample.")
        r = self.client.get(f"/guides/preview/{self.tool.preview_token}/")
        self.assertContains(r, "Frequently asked questions")
        self.assertContains(r, "Why light it?</h3>")

    def test_creators_text_is_shown_as_text(self):
        Section.objects.create(version=self.v, heading="H", text="<script>x</script> see https://example.org/a")
        body = self.client.get(f"/guides/preview/{self.tool.preview_token}/").content.decode()
        self.assertIn("&lt;script&gt;x&lt;/script&gt;", body)
        self.assertIn('<a href="https://example.org/a" rel="nofollow">', body)
        self.assertNotIn("style=", body)


class Roles(Base):
    def test_only_the_owner_and_admins_reach_a_tool(self):
        urls = (
            f"/manage/guides/{self.tool.pk}/",
            f"/manage/guides/version/{self.v.pk}/",
            f"/manage/guides/version/{self.v.pk}/add/step/",
            f"/manage/guides/item/step/{self.steps[0].pk}/",
            f"/manage/guides/item/step/{self.steps[0].pk}/delete/",
        )
        for user, status in ((self.maker, 200), (self.admin, 200), (self.other, 403), (self.basic, 403)):
            self.client.force_login(user)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, status, (user, url))
        self.client.force_login(self.other)
        self.client.post(f"/manage/guides/item/step/{self.steps[0].pk}/delete/")
        self.client.post(f"/manage/guides/item/step/{self.steps[0].pk}/move/", {"direction": "down"})
        self.assertEqual(self.titles(), ["Cut", "Drill", "Solder"])
        self.client.logout()
        self.assertEqual(self.client.get(urls[0]).status_code, 302)

    def test_lists_and_landing(self):
        self.client.force_login(self.basic)
        self.assertEqual(self.client.get("/manage/guides/").status_code, 403)
        self.assertEqual(self.client.get("/manage/guides/add/").status_code, 403)
        self.client.force_login(self.other)
        self.assertRedirects(self.client.get("/manage/"), "/manage/guides/")
        self.assertNotContains(self.client.get("/manage/guides/"), "Lamp")
        self.client.force_login(self.maker)
        self.assertContains(self.client.get("/manage/guides/"), "Lamp")

    def test_creator_adds_their_own_tool_only(self):
        self.client.force_login(self.other)
        data = {"name": "Lamp", "creator_name": "O", "owner": self.maker.pk, "hidden": "on"}
        self.client.post("/manage/guides/add/", data)
        tool = Tool.objects.get(slug="lamp-2")
        self.assertEqual((tool.owner, tool.hidden, tool.versions.get().license), (self.other, False, "cc-by"))

    def test_admin_makes_a_creator_in_people(self):
        self.client.force_login(self.admin)
        data = {"email": "b@example.org", "display_name": "B", "role": "basic", "is_active": "on"}
        self.client.post("/manage/people/add/", data | {"tool_trusted": "on"})
        self.assertFalse(User.objects.filter(email="b@example.org").exists())  # trusted needs creator
        self.client.post("/manage/people/add/", data | {"tool_creator": "on"})
        self.assertTrue(User.objects.get(email="b@example.org").tool_creator)
        self.assertTrue(AuditEntry.objects.get(action="user.create").detail["tool_creator"])

    def test_reviewed_creator_cannot_rename_a_published_tool(self):
        self.client.force_login(self.maker)
        self.assertEqual(self.client.get(f"/manage/guides/{self.tool.pk}/details/").status_code, 200)
        self.publish()
        self.client.force_login(self.maker)
        self.assertEqual(self.client.get(f"/manage/guides/{self.tool.pk}/details/").status_code, 403)


class Review(Base):
    def test_review_path(self):
        self.assertEqual(self.act("publish", self.maker).status_code, 403)
        self.act("submit", self.maker)
        self.v.refresh_from_db()
        self.assertEqual(self.v.state, State.SUBMITTED)
        self.assertEqual(self.client.get(f"/manage/guides/version/{self.v.pk}/").status_code, 403)  # locked
        self.act("return", self.admin, note="Add a photo")
        self.client.force_login(self.maker)
        self.assertContains(self.client.get(f"/manage/guides/{self.tool.pk}/"), "Add a photo")
        self.act("submit", self.maker)
        self.act("withdraw", self.maker)
        self.act("submit", self.maker)
        self.publish()
        self.assertEqual(self.v.published_by, self.admin)

    def test_trusted_creator_publishes_unless_words_need_a_look(self):
        User.objects.filter(pk=self.maker.pk).update(tool_trusted=True)
        self.maker.refresh_from_db()
        part = Part.objects.create(version=self.v, name="Tray", comment="not for food")
        self.assertEqual(self.act("publish", self.maker).status_code, 403)
        self.assertContains(self.client.get(f"/manage/guides/{self.tool.pk}/"), "Send for review")
        part.comment = "Taste a small piece and spit it out"  # an identification character, not eating
        part.save()
        self.assertEqual(self.v.flagged_words(), [])
        part.comment = "tasty"
        part.save()
        self.assertEqual(self.v.flagged_words(), ["tasty"])
        part.delete()
        self.act("publish", self.maker)
        self.v.refresh_from_db()
        self.assertEqual(self.v.state, State.PUBLISHED)

    def test_only_what_was_looked_at_is_published(self):
        self.act("submit", self.maker)
        seen = self.v.stamp()
        self.act("withdraw", self.maker)
        self.client.post(f"/manage/guides/item/step/{self.steps[0].pk}/", {"title": "Something else"})
        self.act("submit", self.maker)
        self.assertContains(self.client.get("/manage/guides/"), "Lamp")
        self.act("publish", self.admin, stamp=seen)
        self.v.refresh_from_db()
        self.assertEqual(self.v.state, State.SUBMITTED)
        self.client.force_login(self.admin)
        page = self.client.get(f"/manage/guides/{self.tool.pk}/")
        self.assertContains(page, "something changed after you opened the page")
        self.act("publish", self.admin, stamp=page.context["stamp"])
        self.v.refresh_from_db()
        self.assertEqual(self.v.state, State.PUBLISHED)

    def test_names(self):
        url = f"/manage/guides/{self.tool.pk}/details/"
        User.objects.filter(pk=self.maker.pk).update(tool_trusted=True)
        self.act("submit", self.maker)
        self.assertEqual(self.client.get(url).status_code, 403)  # not while it waits for review
        self.publish()
        self.client.force_login(self.maker)
        for data in ({"name": "Edible lamp", "creator_name": "M"}, {"name": "Lamp", "creator_name": "Edible M"}):
            self.assertContains(self.client.post(url, data), "nothing about eating")
        self.client.post(url, {"name": "Lamp 2", "creator_name": "M"})
        self.tool.refresh_from_db()
        self.assertEqual(self.tool.name, "Lamp 2")

    def test_not_ready(self):
        Version.objects.filter(pk=self.v.pk).update(license="")
        self.act("submit", self.maker)
        self.act("publish", self.admin)
        self.v.refresh_from_db()
        self.assertEqual(self.v.state, State.DRAFT)


class Editing(Base):
    def post(self, path, data=None):
        self.client.force_login(self.maker)
        return self.client.post(f"/manage/guides/{path}", data or {})

    def test_steps_move_add_after_edit_and_delete(self):
        cut, drill, solder = self.steps
        self.post(f"item/step/{solder.pk}/move/", {"direction": "up"})
        self.assertEqual(self.titles(), ["Cut", "Solder", "Drill"])
        self.post(f"item/step/{cut.pk}/move/", {"direction": "up"})  # already first
        self.assertEqual(self.titles(), ["Cut", "Solder", "Drill"])
        self.post(f"version/{self.v.pk}/add/step/?after={cut.pk}", {"title": "Trim"})
        self.assertEqual(self.titles(), ["Cut", "Trim", "Solder", "Drill"])
        self.post(f"item/step/{drill.pk}/", {"title": "Drill holes"})
        self.post(f"item/step/{solder.pk}/delete/")
        self.assertEqual(self.titles(), ["Cut", "Trim", "Drill holes"])

    def test_every_kind_can_be_added(self):
        self.post(f"version/{self.v.pk}/add/part/", {"name": "LED", "source": "Shop", "source_url": "https://x.org/"})
        self.post(f"version/{self.v.pk}/add/video/", {"title": "Cutting", "url": "https://x.org/v"})
        self.post(f"version/{self.v.pk}/add/section/", {"heading": "Why", "text": "So", "placement": "after"})
        self.post(f"version/{self.v.pk}/add/question/", {"question": "Q?", "answer": "Yes"})
        for kind in (Part, Video, Section, Question):
            self.assertEqual(kind.objects.filter(version=self.v).count(), 1, kind)
        self.assertEqual(self.post(f"version/{self.v.pk}/add/nothing/").status_code, 404)
        self.post(f"version/{self.v.pk}/add/video/", {"title": "Bad", "url": "javascript:alert(1)"})
        self.assertEqual(Video.objects.count(), 1)

    def test_the_work_page_shows_each_parts_source_and_the_license(self):
        Part.objects.create(version=self.v, name="LED", quantity="8", source="Shop", source_url="https://x.org/led")
        Part.objects.create(version=self.v, name="Solder")
        self.client.force_login(self.maker)
        r = self.client.get(f"/manage/guides/{self.tool.pk}/")
        self.assertContains(r, 'Source: <a href="https://x.org/led" rel="noopener nofollow">Shop</a>')
        self.assertContains(r, "Source: not given")
        self.assertContains(r, "CC BY 4.0: anyone may reuse it")
        self.assertContains(r, f'href="http://testserver/guides/preview/{self.tool.preview_token}/" target="_blank"')
        self.assertContains(r, "Preview this draft")

    def add_photo(self, file, goes_with="", **data):
        return self.post(
            f"version/{self.v.pk}/add/photo/", {"file": file, "goes_with": goes_with, "alt": "A tray"} | data
        )

    def test_photo_is_resized_cleaned_and_shown_with_its_step(self):
        exif = Pillow.Exif()
        exif[0x010F] = "SecretCamera"
        self.add_photo(photo_file(exif=exif), f"step-{self.steps[1].pk}")
        p = Photo.objects.get()
        self.assertEqual((p.step, p.image.width, p.image.height), (self.steps[1], 1600, 800))
        self.assertNotIn(b"SecretCamera", bytes(p.image.data))
        self.client.logout()
        r = self.client.get(p.image.get_absolute_url())
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/jpeg"))
        page = self.client.get(f"/guides/preview/{self.tool.preview_token}/")
        self.assertContains(page, 'alt="A tray"')
        self.assertContains(page, f'<a class="enlarge" href="{p.image.get_absolute_url()}" target="_blank"')
        self.assertContains(page, "Click a photo to see it full size")
        small = self.add_photo(photo_file((499, 392)), f"step-{self.steps[0].pk}")
        self.assertEqual(small.status_code, 302)
        page = self.client.get(f"/guides/preview/{self.tool.preview_token}/")
        self.assertContains(page, 'class="enlarge"', count=1)  # the 499-pixel photo is shown at its own size

    def test_a_photo_links_to_full_size_only_when_the_page_draws_it_smaller(self):
        def sizes(*dims):
            return [Photo(image=Image(width=w, height=h)) for w, h in dims]

        self.assertEqual([p.enlarges for p in mark_enlargeable(sizes((499, 392)))], [False])
        self.assertEqual([p.enlarges for p in mark_enlargeable(sizes((1600, 1200)))], [True])
        self.assertEqual([p.enlarges for p in mark_enlargeable(sizes((700, 300)))], [False])  # 640 wide: not a fifth
        self.assertEqual([p.enlarges for p in mark_enlargeable(sizes((499, 392)) * 3)], [True] * 3)  # three in a row

    def test_bad_photos_are_refused(self):
        long_text = PngInfo()
        long_text.add_text("note", "x" * 5_000_000, zip=True)
        for file in (
            SimpleUploadedFile("p.jpg", b"<script>not a photo</script>", content_type="image/jpeg"),
            photo_file((5, 5), "p.gif", "GIF"),
            photo_file((5, 5), "p.png", "PNG", pnginfo=long_text),
        ):
            self.assertContains(self.add_photo(file), "could not be read")
        other = Version.objects.create(tool=Tool.objects.create(slug="o", name="O", owner=self.other))
        theirs = Step.objects.create(version=other, title="Theirs")
        self.assertContains(self.add_photo(photo_file((9, 9)), f"step-{theirs.pk}"), "Select a valid choice")
        self.assertEqual((Photo.objects.count(), Image.objects.count()), (0, 0))

    def test_moving_a_photo_to_another_step_and_deleting_the_step(self):
        self.add_photo(photo_file((9, 9)))
        p = Photo.objects.get()
        self.post(f"item/photo/{p.pk}/", {"alt": "Moved", "goes_with": f"step-{self.steps[0].pk}"})
        p.refresh_from_db()
        self.assertEqual((p.step, p.alt), (self.steps[0], "Moved"))
        self.post(f"item/step/{self.steps[0].pk}/delete/")
        self.assertEqual((Photo.objects.count(), Image.objects.count()), (0, 0))


class History(Base):
    def test_published_version_is_locked_and_the_next_starts_as_a_copy(self):
        self.client.force_login(self.maker)
        image = Image.objects.create(width=1, height=1, data=b"x")
        Photo.objects.create(version=self.v, step=self.steps[2], image=image, alt="Solder")
        self.publish()
        for path in (
            f"item/step/{self.steps[0].pk}/",
            f"version/{self.v.pk}/add/step/",
            f"version/{self.v.pk}/discard/",
        ):
            self.assertEqual(self.client.post(f"/manage/guides/{path}", {"title": "x"}).status_code, 403, path)
        locked = "Published versions are locked. To make changes, click"
        self.assertContains(self.client.get(f"/manage/guides/{self.tool.pk}/"), locked)
        self.act("new", self.maker)
        work = self.client.get(f"/manage/guides/{self.tool.pk}/")
        self.assertNotContains(work, locked)
        draft = self.tool.open_version
        self.assertContains(work, "the What changed box under Edit introduction and license.")
        self.assertContains(
            work, f'<a href="/manage/guides/version/{draft.pk}/">Edit introduction and license</a></div>'
        )
        self.assertEqual((draft.number, self.titles(draft)), ("1.1", ["Cut", "Drill", "Solder"]))
        copied = draft.photos.get()
        self.assertEqual((copied.image, copied.step.title, copied.step.version), (image, "Solder", draft))
        draft.steps.get(title="Drill").delete()
        self.assertEqual(self.titles(), ["Cut", "Drill", "Solder"])  # the published one is untouched
        self.act("publish", self.admin, draft)
        draft.refresh_from_db()
        self.assertEqual(draft.state, State.DRAFT)  # must say what changed
        Version.objects.filter(pk=draft.pk).update(what_changed="No drilling")
        self.publish(draft)
        self.client.logout()
        self.assertNotContains(self.client.get("/guides/lamp/"), "Drill</span>")
        old = self.client.get("/guides/lamp/v/1.0/")
        self.assertContains(old, "Drill</span>")
        self.assertContains(old, "See the newest version")
        self.assertContains(old, "No drilling")

    def test_deleting_the_only_version_says_it_deletes_the_guide(self):
        self.client.force_login(self.maker)
        url = f"/manage/guides/version/{self.v.pk}/discard/"
        self.assertContains(self.client.get(url), "deletes the whole guide")
        self.client.post(url)
        self.assertFalse(Tool.objects.exists())

    def test_long_version_numbers_are_refused(self):
        self.client.force_login(self.maker)
        r = self.client.post(f"/manage/guides/version/{self.v.pk}/", {"number": "202612191200", "license": "cc-by"})
        self.assertContains(r, "Use numbers and dots")

    def test_an_older_version_can_be_brought_back(self):
        self.publish()
        self.act("new", self.maker)
        self.act("new", self.maker)  # one open version at a time
        self.assertEqual(self.tool.versions.count(), 2)
        self.act("discard", self.maker, self.tool.open_version)
        self.assertEqual(self.tool.versions.count(), 1)
        self.act("new", self.maker)
        self.assertEqual(self.titles(self.tool.open_version), ["Cut", "Drill", "Solder"])


class Problems(Base):
    url = "/manage/guides/problem/?page=/manage/guides/1/"

    def test_a_creators_report_is_saved_and_emailed_and_an_admin_closes_it(self):
        self.client.force_login(self.maker)
        self.assertContains(self.client.get(f"/manage/guides/{self.tool.pk}/"), "Report a problem")
        self.client.post(self.url, {"text": "Save does nothing"})
        report = ProblemReport.objects.get()
        self.assertEqual((report.reporter, report.page), (self.maker, "/manage/guides/1/"))
        (sent,) = mail.outbox
        self.assertEqual((sent.to, sent.reply_to), (["contact@gulfcoastfungi.com"], ["maker@example.org"]))
        self.assertIn("Save does nothing", sent.body)
        self.assertNotContains(self.client.get("/manage/guides/"), "Save does nothing")
        self.assertEqual(self.client.post(f"/manage/guides/problem/{report.pk}/done/").status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get("/manage/guides/"), "Save does nothing")
        self.client.post(f"/manage/guides/problem/{report.pk}/done/")
        self.assertNotContains(self.client.get("/manage/guides/"), "Save does nothing")

    def test_a_report_survives_a_mail_failure(self):
        self.client.force_login(self.maker)
        with mock.patch("builds.manage_views.EmailMessage.send", side_effect=OSError):
            self.assertEqual(self.client.post(self.url, {"text": "Broken"}).status_code, 302)
        self.assertEqual(ProblemReport.objects.count(), 1)

    def test_only_creators_and_admins_report(self):
        self.client.force_login(self.basic)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_a_page_address_is_only_ever_a_path_on_this_site(self):
        self.client.force_login(self.maker)
        for page in ("javascript:alert(1)", "//example.org/", "https://example.org/"):
            self.client.post("/manage/guides/problem/", QUERY_STRING=f"page={page}", data={"text": "x"})
        self.assertEqual(set(ProblemReport.objects.values_list("page", flat=True)), {""})


class FirstSignIn(Base):
    def test_an_invited_creator_signs_in_and_edits(self):
        """The whole path of a new creator: added in People, temporary password, own password, their tool, an edit."""
        self.client.force_login(self.admin)
        data = {"email": "new@example.org", "display_name": "New", "role": "basic", "is_active": "on"}
        r = self.client.post("/manage/people/add/", data | {"tool_creator": "on"}, follow=True)
        temp = str(list(r.context["messages"])[0]).rsplit(" ", 1)[1]
        self.tool.owner = User.objects.get(email="new@example.org")
        self.tool.save()
        self.client.logout()
        r = self.client.post("/accounts/login/", {"login": "new@example.org", "password": temp}, follow=True)
        self.assertEqual(r.redirect_chain[-1][0], "/accounts/password/change/")
        own = "a-much-longer-one-456"
        self.client.post("/accounts/password/change/", {"oldpassword": temp, "password1": own, "password2": own})
        self.assertContains(self.client.get("/manage/", follow=True), "Lamp")
        self.assertContains(self.client.get(f"/manage/guides/{self.tool.pk}/"), "+ Add a part")
        self.client.post(f"/manage/guides/version/{self.v.pk}/add/part/", {"name": "LED"})
        self.assertEqual(self.v.parts.get().name, "LED")
