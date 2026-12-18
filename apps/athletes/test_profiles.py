from django.test import TestCase
from django.urls import reverse


class ProfileTests(TestCase):
    def test_no_archived_identity_or_fabricated_seasons(self):
        self.assertEqual(self.client.get("/profile/55/").status_code, 404)
        url = reverse("core:athlete_profile", args=[55])
        self.assertEqual(self.client.get(url).status_code, 404)
