from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models, transaction
from django.utils import timezone

TRIAL_DAYS = 14


class UserManager(BaseUserManager):
    use_in_migrations = True

    def get_by_natural_key(self, email):
        # Login is case-insensitive: "Sam@Cafe.co.uk" and "sam@cafe.co.uk" are the same owner.
        return self.get(email__iexact=email)

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required.")
        user = self.model(email=email.strip().lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra["is_staff"] = True
        extra["is_superuser"] = True
        return self._create_user(email, password, **extra)

    @transaction.atomic
    def create_owner(self, *, email, password, business_name, business_type, phone=""):
        """Sign-up: a new business on a 14-day trial, owned by a new user."""
        business = Business.objects.create(
            name=business_name,
            type=business_type,
            trial_ends_at=timezone.now() + timedelta(days=TRIAL_DAYS),
        )
        user = self.create_user(email, password, business=business, role=User.Role.OWNER, phone=phone)
        business.owner = user
        business.save(update_fields=["owner", "updated_at"])
        return user


class User(AbstractBaseUser, PermissionsMixin):
    """Business owners and managers. Staff members never get a User — they use magic links."""

    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=16, blank=True, help_text="UK mobile, E.164. Used for escalations.")
    business = models.ForeignKey(
        "Business", null=True, blank=True, on_delete=models.CASCADE, related_name="users"
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.OWNER)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False, help_text="Django admin access (not a staff member).")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"

    class Meta:
        db_table = "users"

    def __str__(self):
        return self.email

    @property
    def is_owner(self) -> bool:
        return self.role == self.Role.OWNER


class Business(models.Model):
    class Type(models.TextChoices):
        CAFE = "cafe", "Cafe"
        RESTAURANT = "restaurant", "Restaurant"
        RETAIL = "retail", "Retail"
        SALON = "salon", "Salon"
        OTHER = "other", "Other"

    class Tier(models.TextChoices):
        TRIAL = "trial", "Trial"
        STARTER = "starter", "Starter"
        PRO = "pro", "Pro"

    name = models.CharField(max_length=120)
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.CAFE)
    timezone = models.CharField(max_length=64, default="Europe/London")
    owner = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_businesses"
    )
    subscription_tier = models.CharField(max_length=10, choices=Tier.choices, default=Tier.TRIAL)
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    stripe_customer_id = models.CharField(max_length=64, blank=True)
    stripe_subscription_id = models.CharField(max_length=64, blank=True)
    # Mirrors Stripe: trialing / active / past_due / canceled / unpaid / incomplete… ("" = never subscribed)
    subscription_status = models.CharField(max_length=20, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    shift_reminders = models.BooleanField(default=True, help_text="Text staff the evening before each shift.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "businesses"
        verbose_name_plural = "businesses"

    def __str__(self):
        return self.name

    def today(self) -> date:
        """Today's date where the business is, not where the server is."""
        return timezone.now().astimezone(ZoneInfo(self.timezone)).date()
