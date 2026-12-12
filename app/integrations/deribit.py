import asyncio
import math
from typing import Any

import aiohttp

from app.core.config import settings


class DeribitClient:
    """Small async client for Deribit's public index-price endpoint."""

    def __init__(self, base_url: str | None = None, timeout_seconds: float | None = None):
        self.base_url = (base_url or settings.deribit_base_url).rstrip("/")
        self.timeout_seconds = timeout_seconds or settings.request_timeout_seconds

    async def get_index_price(self, ticker: str) -> float:
        timeout = aiohttp.ClientTimeout(total=self.timeout_seconds)
        url = f"{self.base_url}/public/get_index_price"
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, params={"index_name": ticker}) as response:
                response.raise_for_status()
                payload: dict[str, Any] = await response.json()
        return parse_index_price(payload, ticker)

    async def get_prices(self, tickers: tuple[str, ...] = ("btc_usd", "eth_usd")) -> dict[str, float]:
        results = await asyncio.gather(*(self.get_index_price(ticker) for ticker in tickers))
        return dict(zip(tickers, results, strict=True))


def parse_index_price(payload: dict[str, Any], ticker: str) -> float:
    try:
        value = payload["result"]["index_price"]
        if isinstance(value, bool):
            raise ValueError("boolean is not a price")
        price = float(value)
        if not math.isfinite(price) or price <= 0:
            raise ValueError("price must be finite and positive")
        return price
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"Invalid Deribit quote for {ticker}") from exc
