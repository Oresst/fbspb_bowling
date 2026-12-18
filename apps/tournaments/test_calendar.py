import json
from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import Permission, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.core.models import Year
from apps.documents.models import Document, DocumentType
from .models import Calendar, Tournament


class CalendarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.year = Year.objects.create(year=2026)
        cls.admin = User.objects.create_superuser(username="calendar-admin")
        cls.docs = {
            kind: Document.objects.create(
                year=cls.year, type=kind, title=kind.label,
                filename="Файл.pdf", file_key=f"documents/{kind.value}.pdf",
            )
            for kind in DocumentType
        }
        cls.regulation = cls.docs[DocumentType.REGULATION]
        cls.details = {
            "year": cls.year, "name": "Кубок", "venue": "СПб",
            "starts_on": date(2026, 5, 31), "ends_on": date(2026, 6, 1),
        }

    def test_admin_regulation_choices(self):
        self.client.force_login(self.admin)
        url = reverse("admin:tournaments_calendar_add")
        form = self.client.get(url).context["adminform"].form
        self.assertEqual(list(form.fields["regulation"].queryset), [self.regulation])
        data = dict(self.details, year=self.year.pk, regulation=self.docs[DocumentType.RATING].pk)
        response = self.client.post(url, data)
        self.assertIn("regulation", response.context["adminform"].form.errors)
        self.assertFalse(Calendar.objects.exists())
        data["regulation"] = self.regulation.pk
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(Calendar.objects.get().regulation, self.regulation)

    def test_validation(self):
        Calendar(**self.details).full_clean()
        entry = Calendar.objects.create(**self.details, regulation=self.regulation)
        entry.ends_on = date(2026, 5, 1)
        with self.assertRaises(ValidationError):
            entry.full_clean()
        self.regulation.type = DocumentType.AWARD_ORDER
        with self.assertRaises(ValidationError):
            self.regulation.full_clean()

    @patch("apps.core.views.timezone.localdate", return_value=date(2026, 5, 31))
    def test_regulation_links(self, _today):
        Calendar.objects.create(**self.details, regulation=self.regulation)
        Calendar.objects.create(**dict(self.details, name="Финал"))
        with self.assertNumQueries(1):
            response = self.client.get(reverse("core:home"))
        events = json.loads(response.context["tournament_data"])
        self.assertEqual(events[0]["regulation_url"], self.regulation.file_key.url)
        self.assertIsNone(events[1]["regulation_url"])

    @patch("apps.core.views.timezone.localdate", return_value=date(2026, 5, 31))
    def test_full_calendar(self, _today):
        Calendar.objects.create(**self.details, regulation=self.regulation)
        previous = Year.objects.create(year=2025)
        Document.objects.create(
            year=previous, type=DocumentType.CALENDAR, title="Прошлый год",
            filename="2025.pdf", file_key="2025/calendar/plan.pdf",
        )
        with self.assertNumQueries(2):
            response = self.client.get(reverse("core:calendar"))
        self.assertTemplateUsed(response, "core/calendar.html")
        self.assertContains(response, self.docs[DocumentType.CALENDAR].file_key.url)
        self.assertNotContains(response, "2025/calendar/plan.pdf")
        self.assertEqual(len(response.context["months"]), 12)
        home = self.client.get(reverse("core:home"))
        self.assertContains(home, reverse("core:calendar"), count=3)
        self.assertEqual(response.context["tournament_data"], home.context["tournament_data"])

    @patch("apps.core.views.timezone.localdate", return_value=date(2027, 1, 1))
    def test_calendar_without_document_or_events(self, _today):
        response = self.client.get(reverse("core:calendar"))
        self.assertNotContains(response, 'class="btn pdf"')
        self.assertEqual(response.context["tournament_data"], "[]")
        self.assertContains(response, 'data-year="2027"')

    def test_clear_all_years_preserves_documents_and_results(self):
        self.client.force_login(self.admin)
        Calendar.objects.create(**self.details, regulation=self.regulation)
        other_year = Year.objects.create(year=2027)
        Calendar.objects.create(**dict(self.details, year=other_year, starts_on=date(2027, 1, 1),
                                       ends_on=date(2027, 1, 1)))
        result = Tournament.objects.create(**self.details, tournament_type="baker_fives")
        listing = reverse("admin:tournaments_calendar_changelist")
        url = reverse("admin:tournaments_calendar_clear")
        self.assertContains(self.client.get(listing, {"year__id__exact": self.year.pk}), url)
        confirmation = self.client.get(url)
        self.assertEqual(confirmation.context["count"], 2)
        self.assertEqual(Calendar.objects.count(), 2)
        response = self.client.post(url, {"snapshot": confirmation.context["snapshot"]})
        self.assertRedirects(response, listing)
        self.assertFalse(Calendar.objects.exists())
        self.assertTrue(Tournament.objects.filter(pk=result.pk).exists())
        self.assertTrue(Document.objects.filter(pk=self.regulation.pk).exists())
        self.assertEqual(Year.objects.count(), 2)
        self.assertNotContains(self.client.get(listing), url)

    def test_clear_requires_fresh_confirmation(self):
        self.client.force_login(self.admin)
        url = reverse("admin:tournaments_calendar_clear")
        Calendar.objects.create(**self.details)
        snapshot = self.client.get(url).context["snapshot"]
        Calendar.objects.create(**dict(self.details, name="Новый турнир"))
        self.client.post(url, {"snapshot": snapshot})
        self.client.post(url)
        self.assertEqual(Calendar.objects.count(), 2)

    def test_clear_requires_delete_permission(self):
        staff = User.objects.create_user(username="viewer", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_calendar"))
        self.client.force_login(staff)
        Calendar.objects.create(**self.details)
        url = reverse("admin:tournaments_calendar_clear")
        self.assertNotContains(self.client.get(reverse("admin:tournaments_calendar_changelist")), url)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertEqual(Calendar.objects.count(), 1)
