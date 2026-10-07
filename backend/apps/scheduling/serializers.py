from datetime import timedelta

from rest_framework import serializers

from apps.staff.models import StaffMember

from .models import Schedule, Shift, ShiftTemplate


def _clean_role(value: str) -> str:
    return " ".join(value.split()).lower()


class ShiftTemplateSerializer(serializers.ModelSerializer):
    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")

    class Meta:
        model = ShiftTemplate
        fields = ["id", "weekday", "start_time", "end_time", "role", "headcount"]

    def validate_role(self, value):
        return _clean_role(value)

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start == end:
            raise serializers.ValidationError({"end_time": "A shift needs a different start and end time."})
        return attrs


class CopyDaySerializer(serializers.Serializer):
    from_weekday = serializers.IntegerField(min_value=0, max_value=6)
    to_weekdays = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=6), allow_empty=False, max_length=7)

    def validate(self, attrs):
        attrs["to_weekdays"] = sorted(set(attrs["to_weekdays"]) - {attrs["from_weekday"]})
        if not attrs["to_weekdays"]:
            raise serializers.ValidationError({"to_weekdays": "Pick at least one other day."})
        return attrs


class ShiftWriteSerializer(serializers.ModelSerializer):
    """Owner adds or changes a shift by hand. Anything saved here becomes an override."""

    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")

    class Meta:
        model = Shift
        fields = ["id", "schedule", "staff", "date", "start_time", "end_time", "role_required"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        business = self.context["request"].user.business
        self.fields["schedule"].queryset = Schedule.objects.filter(business=business)
        self.fields["staff"].queryset = StaffMember.objects.filter(business=business, is_active=True)
        if self.instance is not None:
            self.fields["schedule"].read_only = True

    def validate_role_required(self, value):
        return _clean_role(value)

    def validate(self, attrs):
        schedule = attrs.get("schedule") or self.instance.schedule
        day = attrs.get("date", getattr(self.instance, "date", None))
        if day is None:
            raise serializers.ValidationError({"date": "Pick a day."})
        if not schedule.week_start_date <= day <= schedule.week_start_date + timedelta(days=6):
            raise serializers.ValidationError({"date": "That day isn't in this week's rota."})
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start == end:
            raise serializers.ValidationError({"end_time": "A shift needs a different start and end time."})
        attrs["is_override"] = True
        attrs["confidence"] = None
        return attrs


class GenerateSerializer(serializers.Serializer):
    week_start = serializers.DateField()
