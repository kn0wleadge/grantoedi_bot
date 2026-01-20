from aiogram import Router

from app.handlers.start import router as start_router
from app.handlers.booking import router as booking_router
from app.handlers.admin import router as admin_router

router = Router()
router.include_router(start_router)
router.include_router(booking_router)
router.include_router(admin_router)
