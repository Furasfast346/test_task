import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.price import Price
from app.repositories.prices import PriceRepository


def test_snapshot_rolls_back_if_one_quote_is_invalid():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        with pytest.raises(IntegrityError):
            PriceRepository(session).create_snapshot({"btc_usd": 100.0, "eth_usd": None}, 123)
    with Session(engine) as session:
        assert list(session.scalars(select(Price))) == []
