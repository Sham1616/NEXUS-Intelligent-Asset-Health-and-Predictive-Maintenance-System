from fastapi import APIRouter

from app.api import alerts, assets, auth, dashboard, notifications, predictions, sensors, simulator, users, work_orders

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(assets.router)
api_router.include_router(sensors.router)
api_router.include_router(predictions.router)
api_router.include_router(alerts.router)
api_router.include_router(work_orders.router)
api_router.include_router(dashboard.router)
api_router.include_router(simulator.router)
api_router.include_router(notifications.router)
