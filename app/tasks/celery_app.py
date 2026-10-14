from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "deribit_price_tracker",
    broker=settings.celery_broker_url,
    include=["app.tasks.price_tasks"],
)
celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "collect-index-prices-every-minute": {
            "task": "app.tasks.price_tasks.collect_index_prices",
            "schedule": 60.0,
        }
    },
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
)
