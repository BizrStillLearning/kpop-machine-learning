from fastapi import APIRouter

from app.api.v1 import albums, health, predictions, rankings

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(albums.router)
api_router.include_router(rankings.router)
api_router.include_router(predictions.router)
