from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["created_at", "business", "staff", "channel", "type", "status", "attempts"]
    list_filter = ["status", "channel", "type"]
    search_fields = ["to", "staff__name", "business__name", "provider_id"]
    readonly_fields = [f.name for f in Notification._meta.fields]
