# Routers module - API endpoint definitions

from app.routers.auth import router as auth_router
from app.routers.courses import router as courses_router
from app.routers.learning import router as learning_router
from app.routers.voice import router as voice_router

__all__ = ["auth_router", "courses_router", "learning_router", "voice_router"]
