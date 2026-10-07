from django.contrib import admin

from .models import Availability, TimeOffRequest


@admin.register(Availability)
class AvailabilityAdmin(admin.ModelAdmin):
    list_display = ["staff", "week_start_date", "recurring", "submitted_at"]
    list_filter = ["recurring"]
    search_fields = ["staff__name", "staff__business__name"]


@admin.register(TimeOffRequest)
class TimeOffRequestAdmin(admin.ModelAdmin):
    list_display = ["staff", "start_date", "end_date", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["staff__name", "staff__business__name"]
