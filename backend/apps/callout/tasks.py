from celery import shared_task

from .services import sweep


@shared_task
def sweep_callouts():
    """Every minute (beat): send next waves of cover requests and escalate to owners."""
    sweep()
