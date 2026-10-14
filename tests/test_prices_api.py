import os
os.environ["DATABASE_URL"] = "sqlite://"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.price import Price

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(engine)


def override_get_db():
    with TestingSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def setup_function():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestingSessionLocal() as session:
        session.add_all([
            Price(ticker="btc_usd", price=60000, timestamp=1791936000),
            Price(ticker="btc_usd", price=61000, timestamp=1792022400),
            Price(ticker="eth_usd", price=2500, timestamp=1792022400),
        ])
        session.commit()


def test_get_all_prices_requires_ticker_and_returns_matching_rows():
    response = client.get("/api/v1/prices", params={"ticker": "btc_usd"})
    assert response.status_code == 200
    assert response.json()["count"] == 2
    assert all(row["ticker"] == "btc_usd" for row in response.json()["items"])


def test_latest_price_returns_most_recent_record():
    response = client.get("/api/v1/prices/latest", params={"ticker": "btc_usd"})
    assert response.status_code == 200
    assert response.json()["price"] == 61000


def test_latest_price_returns_404_when_ticker_has_no_data():
    response = client.get("/api/v1/prices/latest", params={"ticker": "sol_usd"})
    assert response.status_code == 404


def test_date_filter_uses_utc_day():
    response = client.get("/api/v1/prices/by-date", params={"ticker": "btc_usd", "date": "2026-10-14"})
    assert response.status_code == 200
    assert response.json()["count"] == 1


def test_all_prices_requires_ticker():
    response = client.get("/api/v1/prices")
    assert response.status_code == 422
