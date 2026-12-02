"""API v1 router aggregator."""

from fastapi import APIRouter

from quant_api.routers import (
    agents,
    alerts,
    auth,
    engineering,
    health,
    intelligence,
    journal,
    market_data,
    news,
    options,
    paper_trading,
    profile,
    research,
    users,
)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(profile.router)
api_v1_router.include_router(market_data.router)
api_v1_router.include_router(intelligence.router)
api_v1_router.include_router(news.router)
api_v1_router.include_router(alerts.router)
api_v1_router.include_router(agents.router)
api_v1_router.include_router(options.router)
api_v1_router.include_router(research.router)
api_v1_router.include_router(paper_trading.router)
api_v1_router.include_router(journal.router)
api_v1_router.include_router(engineering.router)
