from fastapi import FastAPI

from app.api.routes.prices import router as prices_router

app = FastAPI(
    title="Deribit Price Tracker",
    description="Historical BTC and ETH index prices collected from Deribit.",
    version="1.0.0",
)
app.include_router(prices_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
