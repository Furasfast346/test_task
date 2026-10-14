from pydantic import BaseModel, ConfigDict, Field


class PriceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticker: str
    price: float
    timestamp: int


class LatestPriceOut(BaseModel):
    ticker: str
    price: float
    timestamp: int


class PriceListOut(BaseModel):
    items: list[PriceOut]
    count: int


class DatePriceListOut(BaseModel):
    ticker: str
    date: str
    items: list[PriceOut]
    count: int
