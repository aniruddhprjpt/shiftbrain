from zoneinfo import available_timezones

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.billing.plans import access
from apps.phone import normalise_uk_mobile

from .models import Business, User


def _clean_phone(value: str) -> str:
    if not value:
        return ""
    try:
        return normalise_uk_mobile(value)
    except ValueError as e:
        raise serializers.ValidationError(str(e))


class BusinessSerializer(serializers.ModelSerializer):
    access = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = ["id", "name", "type", "timezone", "shift_reminders", "subscription_tier", "trial_ends_at", "access", "created_at"]
        read_only_fields = ["id", "subscription_tier", "trial_ends_at", "created_at"]

    def get_access(self, business) -> dict:
        return access(business).as_dict()

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Business name can't be blank.")
        return value

    def validate_timezone(self, value):
        if value not in available_timezones():
            raise serializers.ValidationError("Unknown timezone.")
        return value


class UserSerializer(serializers.ModelSerializer):
    business = BusinessSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "phone", "role", "business"]
        read_only_fields = ["id", "email", "role", "business"]

    def validate_phone(self, value):
        return _clean_phone(value)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    business_name = serializers.CharField(max_length=120)
    business_type = serializers.ChoiceField(choices=Business.Type.choices, default=Business.Type.CAFE)
    phone = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists. Try logging in.")
        return value

    def validate_business_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Business name can't be blank.")
        return value

    def validate_phone(self, value):
        return _clean_phone(value)

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], user=User(email=attrs["email"]))
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": list(e.messages)})
        return attrs

    def create(self, validated_data):
        return User.objects.create_owner(**validated_data)
