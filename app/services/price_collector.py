import asyncio
import time

from app.db.session import SessionLocal
from app.integrations.deribit import DeribitClient
from app.repositories.prices import PriceRepository


class PriceCollector:
    def __init__(self, client: DeribitClient | None = None):
        self.client = client or DeribitClient()

    async def collect(self) -> int:
        prices = await self.client.get_prices()
        timestamp = int(time.time())
        with SessionLocal() as session:
            repository = PriceRepository(session)
            for ticker, price in prices.items():
                repository.create(ticker=ticker, price=price, timestamp=timestamp)
        return len(prices)

    def collect_sync(self) -> int:
        return asyncio.run(self.collect())
