from rest_framework import serializers

from apps.phone import normalise_uk_mobile

from .models import StaffMember

MAX_ROLE_TAGS = 10
MAX_ROLE_TAG_LENGTH = 30


class StaffMemberSerializer(serializers.ModelSerializer):
    magic_link = serializers.CharField(read_only=True)

    class Meta:
        model = StaffMember
        fields = [
            "id",
            "name",
            "phone",
            "email",
            "role_tags",
            "hourly_rate",
            "max_hours_week",
            "seniority_level",
            "preferred_channel",
            "is_active",
            "magic_link",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Name can't be blank.")
        return value

    def validate_phone(self, value):
        if not value or not value.strip():
            return ""
        try:
            return normalise_uk_mobile(value)
        except ValueError as e:
            raise serializers.ValidationError(str(e))

    def validate_email(self, value):
        return value.strip().lower()

    def validate_role_tags(self, value):
        if not isinstance(value, list) or not all(isinstance(t, str) for t in value):
            raise serializers.ValidationError("Must be a list of role names.")
        tags: list[str] = []
        for raw in value:
            tag = " ".join(raw.split()).lower()
            if not tag:
                continue
            if len(tag) > MAX_ROLE_TAG_LENGTH:
                raise serializers.ValidationError(f"Role names must be {MAX_ROLE_TAG_LENGTH} characters or fewer.")
            if tag not in tags:
                tags.append(tag)
        if len(tags) > MAX_ROLE_TAGS:
            raise serializers.ValidationError(f"Up to {MAX_ROLE_TAGS} roles per person.")
        return tags

    def validate(self, attrs):
        def current(field, default=""):
            if field in attrs:
                return attrs[field]
            return getattr(self.instance, field) if self.instance else default

        channel = current("preferred_channel", StaffMember.Channel.SMS)
        phone = current("phone")
        if channel in (StaffMember.Channel.SMS, StaffMember.Channel.WHATSAPP) and not phone:
            raise serializers.ValidationError({"phone": "A mobile number is needed to send texts."})
        if channel == StaffMember.Channel.EMAIL and not current("email"):
            raise serializers.ValidationError({"email": "An email address is needed to send emails."})

        if phone and "phone" in attrs:
            clash = StaffMember.objects.filter(business=self.context["business"], phone=phone)
            if self.instance:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError({"phone": "Another team member already uses this number."})
        return attrs


class StaffPortalSerializer(serializers.ModelSerializer):
    """What a staff member sees on their magic-link page. Never expose rates or other staff."""

    business_name = serializers.CharField(source="business.name", read_only=True)

    class Meta:
        model = StaffMember
        fields = ["name", "role_tags", "business_name"]
