import json
from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.core.models import Year
from apps.documents.models import Document, DocumentType
from .models import Calendar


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
