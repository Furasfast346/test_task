from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.prices import PriceRepository
from app.schemas.price import DatePriceListOut, LatestPriceOut, PriceListOut

router = APIRouter(prefix="/prices", tags=["prices"])
Ticker = Annotated[str, Query(min_length=1, max_length=20, description="Deribit index ticker, e.g. btc_usd")]


@router.get("", response_model=PriceListOut, summary="Get all saved prices for a ticker")
def get_prices(ticker: Ticker, db: Session = Depends(get_db)):
    items = PriceRepository(db).list_by_ticker(ticker.lower())
    return {"items": items, "count": len(items)}


@router.get("/latest", response_model=LatestPriceOut, summary="Get the latest saved price")
def get_latest_price(ticker: Ticker, db: Session = Depends(get_db)):
    item = PriceRepository(db).latest_by_ticker(ticker.lower())
    if item is None:
        raise HTTPException(status_code=404, detail=f"No prices found for ticker '{ticker}'")
    return {"ticker": item.ticker, "price": item.price, "timestamp": item.timestamp}


@router.get("/by-date", response_model=DatePriceListOut, summary="Get saved prices for a UTC date")
def get_prices_by_date(
    ticker: Ticker,
    date: date = Query(..., description="UTC date in YYYY-MM-DD format"),
    db: Session = Depends(get_db),
):
    items = PriceRepository(db).list_by_date(ticker.lower(), date)
    return {"ticker": ticker.lower(), "date": date.isoformat(), "items": items, "count": len(items)}
