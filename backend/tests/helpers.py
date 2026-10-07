from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.accounts.models import User

PASSWORD = "correct-horse-battery"


def make_owner(email="owner@cafe.co.uk", business_name="Bean There"):
    return User.objects.create_owner(
        email=email, password=PASSWORD, business_name=business_name, business_type="cafe"
    )


class BaseAPITest(APITestCase):
    def setUp(self):
        cache.clear()  # throttle counters live in the cache
