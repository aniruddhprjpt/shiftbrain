from django.test import SimpleTestCase

from apps.phone import normalise_uk_mobile


class NormaliseUkMobileTests(SimpleTestCase):
    def test_accepts_common_formats(self):
        for raw in [
            "07700900123",
            "07700 900123",
            "+44 7700 900123",
            "+44 (0)7700 900123",
            "447700900123",
            "0044 7700-900-123",
            "7700900123",
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(normalise_uk_mobile(raw), "+447700900123")

    def test_rejects_non_mobile_and_junk(self):
        for raw in ["", "020 7946 0018", "+1 415 555 0100", "0770090012", "077009001234", "phone"]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                normalise_uk_mobile(raw)
