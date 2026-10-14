from app.services.price_collector import PriceCollector
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.price_tasks.collect_index_prices", autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={"max_retries": 3})
def collect_index_prices() -> int:
    return PriceCollector().collect_sync()
