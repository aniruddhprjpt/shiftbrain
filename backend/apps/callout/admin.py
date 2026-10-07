from django.contrib import admin

from .models import Callout, CalloutRequest


class CalloutRequestInline(admin.TabularInline):
    model = CalloutRequest
    extra = 0
    readonly_fields = ["staff", "sent_at", "response", "responded_at"]


@admin.register(Callout)
class CalloutAdmin(admin.ModelAdmin):
    list_display = ["created_at", "staff", "shift", "status", "replacement", "via"]
    list_filter = ["status", "via"]
    raw_id_fields = ["shift", "staff", "replacement"]
    inlines = [CalloutRequestInline]
