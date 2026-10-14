import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://prices:prices@localhost:5432/prices",
    )
    deribit_base_url: str = os.getenv(
        "DERIBIT_BASE_URL", "https://www.deribit.com/api/v2"
    )
    request_timeout_seconds: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "10"))
    celery_broker_url: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")


settings = Settings()
