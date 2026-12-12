from datetime import date, datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.price import Price


class PriceRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, ticker: str, price: float, timestamp: int) -> Price:
        record = Price(ticker=ticker, price=price, timestamp=timestamp)
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def create_snapshot(self, prices: dict[str, float], timestamp: int) -> None:
        records = [Price(ticker=ticker, price=price, timestamp=timestamp)
                   for ticker, price in prices.items()]
        self.session.add_all(records)
        self.session.commit()

    def list_by_ticker(self, ticker: str) -> list[Price]:
        statement = select(Price).where(Price.ticker == ticker).order_by(Price.timestamp, Price.id)
        return list(self.session.scalars(statement).all())

    def latest_by_ticker(self, ticker: str) -> Price | None:
        statement = (
            select(Price)
            .where(Price.ticker == ticker)
            .order_by(Price.timestamp.desc(), Price.id.desc())
            .limit(1)
        )
        return self.session.scalars(statement).first()

    def list_by_date(self, ticker: str, date_value: date) -> list[Price]:
        start = int(datetime.combine(date_value, datetime.min.time(), tzinfo=timezone.utc).timestamp())
        end = start + 86400
        statement = (
            select(Price)
            .where(Price.ticker == ticker, Price.timestamp >= start, Price.timestamp < end)
            .order_by(Price.timestamp, Price.id)
        )
        return list(self.session.scalars(statement).all())
