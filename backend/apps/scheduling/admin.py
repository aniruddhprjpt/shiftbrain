from django.contrib import admin

from .models import Schedule, Shift, ShiftTemplate


@admin.register(ShiftTemplate)
class ShiftTemplateAdmin(admin.ModelAdmin):
    list_display = ["business", "weekday", "start_time", "end_time", "role", "headcount"]
    list_filter = ["weekday"]
    search_fields = ["business__name"]


class ShiftInline(admin.TabularInline):
    model = Shift
    extra = 0
    raw_id_fields = ["staff"]


@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ["business", "week_start_date", "status", "generated_by", "published_at"]
    list_filter = ["status"]
    search_fields = ["business__name"]
    inlines = [ShiftInline]
