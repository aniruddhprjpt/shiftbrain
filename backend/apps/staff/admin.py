from django.contrib import admin

from .models import StaffMember


@admin.register(StaffMember)
class StaffMemberAdmin(admin.ModelAdmin):
    list_display = ["name", "business", "phone", "preferred_channel", "is_active"]
    list_filter = ["is_active", "preferred_channel"]
    search_fields = ["name", "phone", "email", "business__name"]
    readonly_fields = ["magic_token", "created_at", "updated_at"]
