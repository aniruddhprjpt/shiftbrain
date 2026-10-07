from celery import shared_task

from apps.accounts.models import Business

from .services import store_predictions, train_for


@shared_task
def train_demand_model(business_id: int):
    business = Business.objects.filter(pk=business_id).first()
    if business is None:
        return
    dm = train_for(business)
    if dm:
        store_predictions(business, dm, business.today())


@shared_task
def retrain_all_demand_models():
    """Weekly: every business with sales data gets a fresh model and next fortnight's forecasts."""
    for business_id in Business.objects.filter(demand_data__actual_demand__isnull=False).values_list("id", flat=True).distinct():
        train_demand_model.delay(business_id)
