import pickle

from django.core.validators import MaxValueValidator
from django.db import models


class DemandData(models.Model):
    """Hourly demand. `actual_demand` from uploads; `predicted_demand` written by the weekly job so
    accuracy can be checked once the real numbers arrive."""

    class Source(models.TextChoices):
        CSV = "csv", "CSV upload"
        POS = "pos", "POS integration"
        MANUAL = "manual", "Manual"

    business = models.ForeignKey("accounts.Business", on_delete=models.CASCADE, related_name="demand_data")
    date = models.DateField()
    hour = models.PositiveSmallIntegerField(validators=[MaxValueValidator(23)])
    actual_demand = models.FloatField(null=True, blank=True)
    predicted_demand = models.FloatField(null=True, blank=True)
    data_source = models.CharField(max_length=10, choices=Source.choices, default=Source.CSV)

    class Meta:
        db_table = "demand_data"
        ordering = ["date", "hour"]
        constraints = [models.UniqueConstraint(fields=["business", "date", "hour"], name="uniq_demand_hour")]


class DemandModel(models.Model):
    """The business's trained forecaster. Kept in the database, not on disk: app servers on
    Render/Railway have throwaway filesystems."""

    business = models.OneToOneField("accounts.Business", on_delete=models.CASCADE, related_name="demand_model")
    method = models.CharField(max_length=10, help_text="'model' (gradient boosting) or 'average' (weekday×hour averages).")
    days_of_data = models.PositiveIntegerField()
    first_date = models.DateField()
    last_date = models.DateField()
    mae_pct = models.FloatField(null=True, blank=True, help_text="Typical error on the last week of data, % of average demand.")
    trained_at = models.DateTimeField(auto_now=True)
    blob = models.BinaryField()

    class Meta:
        db_table = "demand_models"

    def forecaster(self):
        # Only ever unpickles bytes this app wrote itself.
        return pickle.loads(self.blob)
