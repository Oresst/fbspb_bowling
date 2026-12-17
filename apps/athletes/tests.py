from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Athlete


class AthleteTests(TestCase):
    def test_gender_is_required(self):
        for gender in (None, "", "unknown"):
            with self.subTest(gender=gender):
                athlete = Athlete(name="Иванов Иван", gender=gender)
                with self.assertRaises(ValidationError) as error:
                    athlete.full_clean()
                self.assertIn("gender", error.exception.message_dict)
                with self.assertRaises(IntegrityError), transaction.atomic():
                    athlete.save()
