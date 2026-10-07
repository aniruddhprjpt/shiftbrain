from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import Business, User

from .helpers import PASSWORD, BaseAPITest, make_owner


class RegisterTests(BaseAPITest):
    def register(self, **overrides):
        data = {"email": "Sam@Cafe.co.uk", "password": PASSWORD, "business_name": "  Bean There ", **overrides}
        return self.client.post("/api/auth/register/", data, format="json")

    def test_creates_owner_and_business_on_trial(self):
        res = self.register(phone="07700 900123")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)

        user = User.objects.get()
        self.assertEqual(user.email, "sam@cafe.co.uk")
        self.assertEqual(user.role, User.Role.OWNER)
        self.assertEqual(user.phone, "+447700900123")
        business = user.business
        self.assertEqual(business.name, "Bean There")
        self.assertEqual(business.owner, user)
        self.assertEqual(business.subscription_tier, Business.Tier.TRIAL)
        self.assertAlmostEqual(business.trial_ends_at, timezone.now() + timedelta(days=14), delta=timedelta(minutes=1))

    def test_duplicate_email_is_case_insensitive(self):
        self.assertEqual(self.register().status_code, 201)
        res = self.register(email="SAM@cafe.co.uk")
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.data)
        self.assertEqual(User.objects.count(), 1)

    def test_weak_password_rejected_without_side_effects(self):
        res = self.register(password="12345678")
        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.data)
        self.assertFalse(Business.objects.exists())

    def test_invalid_phone_rejected(self):
        res = self.register(phone="020 7946 0018")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone", res.data)


class LoginTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        make_owner()

    def test_login_case_insensitive_email(self):
        res = self.client.post("/api/auth/login/", {"email": "OWNER@cafe.co.uk", "password": PASSWORD})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn("access", res.data)

    def test_wrong_password(self):
        res = self.client.post("/api/auth/login/", {"email": "owner@cafe.co.uk", "password": "nope"})
        self.assertEqual(res.status_code, 401)

    def test_login_is_throttled(self):
        for _ in range(10):
            self.client.post("/api/auth/login/", {"email": "owner@cafe.co.uk", "password": "nope"})
        res = self.client.post("/api/auth/login/", {"email": "owner@cafe.co.uk", "password": PASSWORD})
        self.assertEqual(res.status_code, 429)

    def test_logout_blacklists_refresh_token(self):
        tokens = self.client.post("/api/auth/login/", {"email": "owner@cafe.co.uk", "password": PASSWORD}).data
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": tokens["refresh"]}).status_code, 200)
        res = self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(res.status_code, 401)


class MeAndBusinessTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_me_returns_business(self):
        self.client.force_authenticate(self.owner)
        res = self.client.get("/api/auth/me/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["business"]["name"], "Bean There")

    def test_owner_updates_business(self):
        self.client.force_authenticate(self.owner)
        res = self.client.patch("/api/auth/business/", {"name": "Bean Here", "subscription_tier": "pro"})
        self.assertEqual(res.status_code, 200, res.data)
        self.owner.business.refresh_from_db()
        self.assertEqual(self.owner.business.name, "Bean Here")
        self.assertEqual(self.owner.business.subscription_tier, Business.Tier.TRIAL)  # read-only

    def test_invalid_timezone_rejected(self):
        self.client.force_authenticate(self.owner)
        res = self.client.patch("/api/auth/business/", {"timezone": "Mars/Olympus"})
        self.assertEqual(res.status_code, 400)

    def test_manager_cannot_update_business(self):
        manager = User.objects.create_user(
            "manager@cafe.co.uk", PASSWORD, business=self.owner.business, role=User.Role.MANAGER
        )
        self.client.force_authenticate(manager)
        self.assertEqual(self.client.get("/api/auth/business/").status_code, 200)
        self.assertEqual(self.client.patch("/api/auth/business/", {"name": "Hijack"}).status_code, 403)
