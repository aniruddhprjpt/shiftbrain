from apps.staff.models import StaffMember

from .helpers import BaseAPITest, make_owner


def staff_payload(**overrides):
    return {
        "name": "  Priya   Shah ",
        "phone": "07700 900123",
        "role_tags": ["Barista", " barista ", "Cashier"],
        "hourly_rate": "11.44",
        **overrides,
    }


class StaffCrudTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.client.force_authenticate(self.owner)

    def create(self, **overrides):
        return self.client.post("/api/staff/", staff_payload(**overrides), format="json")

    def test_create_normalises_input_and_returns_magic_link(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["name"], "Priya Shah")
        self.assertEqual(res.data["phone"], "+447700900123")
        self.assertEqual(res.data["role_tags"], ["barista", "cashier"])
        self.assertEqual(res.data["max_hours_week"], 48)
        staff = StaffMember.objects.get()
        self.assertEqual(staff.business, self.owner.business)
        self.assertTrue(res.data["magic_link"].endswith(f"/s/{staff.magic_token}"))

    def test_form_encoded_create_is_active(self):
        res = self.client.post("/api/staff/", {"name": "Form Person", "phone": "07700 900555"})  # multipart, no is_active
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["is_active"])

    def test_invalid_phone_rejected(self):
        res = self.create(phone="12345")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone", res.data)

    def test_channel_requires_contact_detail(self):
        res = self.create(phone="")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone", res.data)

        res = self.create(phone="", preferred_channel="email")
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.data)

        res = self.create(phone="", preferred_channel="email", email="Priya@Example.com")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["email"], "priya@example.com")

    def test_max_hours_capped_by_working_time_regulations(self):
        res = self.create(max_hours_week=60)
        self.assertEqual(res.status_code, 400)
        self.assertIn("max_hours_week", res.data)

    def test_negative_rate_and_bad_tags_rejected(self):
        self.assertIn("hourly_rate", self.create(hourly_rate="-1").data)
        self.assertIn("role_tags", self.create(role_tags="barista").data)
        self.assertIn("role_tags", self.create(role_tags=[f"role{i}" for i in range(11)]).data)

    def test_duplicate_phone_within_business_rejected(self):
        self.assertEqual(self.create().status_code, 201)
        res = self.create(name="Someone Else", phone="+447700900123")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone", res.data)

    def test_same_phone_allowed_in_other_business(self):
        self.assertEqual(self.create().status_code, 201)
        self.client.force_authenticate(make_owner("other@shop.co.uk", "Other Shop"))
        self.assertEqual(self.create().status_code, 201)

    def test_patch_keeps_own_phone(self):
        staff_id = self.create().data["id"]
        res = self.client.patch(f"/api/staff/{staff_id}/", {"phone": "07700900123", "seniority_level": 3})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["seniority_level"], 3)

    def test_patch_cannot_drop_phone_while_on_sms(self):
        staff_id = self.create().data["id"]
        res = self.client.patch(f"/api/staff/{staff_id}/", {"phone": ""})
        self.assertEqual(res.status_code, 400)

    def test_other_business_cannot_see_or_touch_staff(self):
        staff_id = self.create().data["id"]
        self.client.force_authenticate(make_owner("other@shop.co.uk", "Other Shop"))
        self.assertEqual(self.client.get("/api/staff/").data, [])
        self.assertEqual(self.client.get(f"/api/staff/{staff_id}/").status_code, 404)
        self.assertEqual(self.client.patch(f"/api/staff/{staff_id}/", {"name": "x"}).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/staff/{staff_id}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/staff/{staff_id}/regenerate-link/").status_code, 404)

    def test_delete_deactivates_and_hides_from_list(self):
        staff_id = self.create().data["id"]
        self.assertEqual(self.client.delete(f"/api/staff/{staff_id}/").status_code, 204)
        self.assertFalse(StaffMember.objects.get(pk=staff_id).is_active)
        self.assertEqual(self.client.get("/api/staff/").data, [])
        self.assertEqual(len(self.client.get("/api/staff/?include_inactive=1").data), 1)

        res = self.client.patch(f"/api/staff/{staff_id}/", {"is_active": True})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(self.client.get("/api/staff/").data), 1)

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/staff/").status_code, 401)


class MagicLinkTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.staff = StaffMember.objects.create(
            business=self.owner.business, name="Priya Shah", phone="+447700900123", hourly_rate="11.44"
        )

    def test_tokens_are_unique_and_long(self):
        other = StaffMember.objects.create(business=self.owner.business, name="Tom", phone="+447700900124")
        self.assertNotEqual(self.staff.magic_token, other.magic_token)
        self.assertGreaterEqual(len(self.staff.magic_token), 40)

    def test_portal_exposes_only_safe_fields(self):
        res = self.client.get(f"/api/portal/{self.staff.magic_token}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data, {"name": "Priya Shah", "role_tags": [], "business_name": "Bean There"})

    def test_unknown_or_inactive_token_404s(self):
        self.assertEqual(self.client.get("/api/portal/not-a-real-token/").status_code, 404)
        self.staff.deactivate()
        self.assertEqual(self.client.get(f"/api/portal/{self.staff.magic_token}/").status_code, 404)

    def test_regenerate_invalidates_old_link(self):
        old = self.staff.magic_token
        self.client.force_authenticate(self.owner)
        res = self.client.post(f"/api/staff/{self.staff.pk}/regenerate-link/")
        self.assertEqual(res.status_code, 200)
        self.staff.refresh_from_db()
        self.assertNotEqual(self.staff.magic_token, old)
        self.assertTrue(res.data["magic_link"].endswith(self.staff.magic_token))
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f"/api/portal/{old}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/portal/{self.staff.magic_token}/").status_code, 200)

    def test_portal_is_throttled(self):
        for _ in range(60):
            self.client.get("/api/portal/guess/")
        self.assertEqual(self.client.get(f"/api/portal/{self.staff.magic_token}/").status_code, 429)
