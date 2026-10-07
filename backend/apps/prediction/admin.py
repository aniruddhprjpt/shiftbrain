from django.contrib import admin

from .models import DemandModel


@admin.register(DemandModel)
class DemandModelAdmin(admin.ModelAdmin):
    list_display = ["business", "method", "days_of_data", "mae_pct", "last_date", "trained_at"]
    exclude = ["blob"]
    readonly_fields = ["business", "method", "days_of_data", "first_date", "last_date", "mae_pct", "trained_at"]
