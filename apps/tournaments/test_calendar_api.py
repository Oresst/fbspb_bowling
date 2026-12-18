from datetime import date

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.models import Year
from apps.documents.models import Document
from .models import Calendar, Tournament


@override_settings(CALENDAR_API_TOKEN="test-token")
class CalendarImportTests(TestCase):
    def setUp(self):
        self.url = reverse("import_calendar")
        self.event = {
            "name": "ПМ 2 тур Р2",
            "starts_on": "2026-02-09",
            "ends_on": "2026-02-10",
            "venue": "Санкт-Петербург",
        }

    def upload(self, *events):
        return self.client.post(
            self.url, {"year": 2026, "events": events}, content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-token",
        )

    def test_authentication_and_method(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(self.url).status_code, 401)
        with override_settings(CALENDAR_API_TOKEN=""):
            self.assertEqual(self.upload(self.event).status_code, 401)
        with override_settings(CALENDAR_API_TOKEN="another"):
            self.assertEqual(self.upload(self.event).status_code, 401)
        self.assertFalse(Year.objects.exists())

    def test_invalid_requests(self):
        auth = {"HTTP_AUTHORIZATION": "Bearer test-token"}
        self.assertEqual(self.client.post(self.url, **auth).status_code, 415)
        for body in ["{", "null", "[]", '{"year":true,"events":[{}]}']:
            response = self.client.post(self.url, body, content_type="application/json", **auth)
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.upload().status_code, 400)

    def test_invalid_batch_is_atomic(self):
        for patch in [
            {"name": " "}, {"venue": None}, {"starts_on": "2026-02-29"},
            {"ends_on": "2026-02-08"}, {"ends_on": "2027-01-01"},
            {"tournament_type": "pins_total"}, {"regulation_id": 1}, {"name": " пм  2 тур р2 "},
        ]:
            with self.subTest(patch=patch):
                response = self.upload(self.event, dict(self.event, **patch))
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["index"], 1)
        self.assertFalse(Year.objects.exists())

    def test_repeat_and_update_preserve_regulation(self):
        another = dict(self.event, name="Кубок СПб")
        self.assertEqual(self.upload(self.event, another).json()["created"], 2)
        self.assertEqual(self.upload(self.event, another).json()["unchanged"], 2)
        entry = Calendar.objects.get(name=self.event["name"])
        entry.regulation = Document.objects.create(
            year=entry.year, type="regulation", title="Регламент", file_key="2026/regulation/a.pdf",
        )
        entry.save()
        response = self.upload(dict(self.event, name="пм 2 тур р2", ends_on="2026-02-11", venue="Площадка"))
        self.assertEqual(response.json()["updated"], 1)
        entry.refresh_from_db()
        self.assertEqual(entry.ends_on, date(2026, 2, 11))
        self.assertEqual(entry.venue, "Площадка")
        self.assertIsNotNone(entry.regulation_id)
        self.assertEqual(Calendar.objects.count(), 2)
        self.assertFalse(Tournament.objects.exists())

    def test_ambiguous_existing_entries(self):
        self.upload(self.event)
        Calendar.objects.create(year=Year.objects.get(), **self.event)
        self.assertEqual(self.upload(self.event).status_code, 409)
