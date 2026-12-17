from django.contrib.staticfiles import finders
from django.test import SimpleTestCase
from django.urls import reverse


class HomeTests(SimpleTestCase):
    def test_home(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Федерация боулинга Санкт-Петербурга")
        self.assertTemplateUsed(response, "base.html")
        self.assertIsNotNone(finders.find("css/base.css"))
