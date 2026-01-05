"""
CogniAdapt Backend Application
Main entry point for the FastAPI application.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import courses_router, learning_router, voice_router
from app.services.cosmos import close_cosmos_service, get_cosmos_service
from app.services.database import close_mongodb_service, get_mongodb_service

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("Starting CogniAdapt Backend...")
    settings = get_settings()
    logger.info(f"Environment: {'DEBUG' if settings.debug else 'PRODUCTION'}")

    # Initialize MongoDB (Guerrilla Stack - prioritized)
    try:
        await get_mongodb_service()
        logger.info("MongoDB connection established (Guerrilla Stack)")
    except Exception as e:
        logger.warning(f"Could not connect to MongoDB: {e}")
        logger.info("MongoDB unavailable - will try Cosmos DB or mock mode")

    # Initialize Cosmos DB (Azure - fallback)
    try:
        await get_cosmos_service()
        logger.info("Cosmos DB connection established")
    except Exception as e:
        logger.warning(f"Could not connect to Cosmos DB: {e}")
        logger.info("Running in mock mode - database operations will be limited")

    yield

    # Shutdown
    logger.info("Shutting down CogniAdapt Backend...")
    await close_mongodb_service()
    await close_cosmos_service()
    logger.info("Cleanup complete")


def create_application() -> FastAPI:
    """
    Application factory function.
    Creates and configures the FastAPI application.
    """
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description="""
        ## CogniAdapt API
        
        An adaptive learning platform that uses AI to break topics down into 
        a Directed Acyclic Graph (DAG) of concepts.
        
        ### Features
        
        - **Course Generation**: AI-powered topic decomposition into learning paths
        - **Adaptive Content**: Personalized content based on prerequisites and accessibility needs
        - **Progress Tracking**: Track mastery through the knowledge graph
        - **Voice Synthesis**: Text-to-speech for accessibility
        
        ### Modules
        
        - **Generator Engine**: Creates knowledge graphs from topics
        - **Learning Engine**: Delivers content and handles quiz grading
        - **Voice Engine**: Text-to-speech synthesis
        """,
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(courses_router)
    app.include_router(learning_router)
    app.include_router(voice_router)

    return app


# Create the application instance
app = create_application()


@app.get("/", tags=["health"])
async def root():
    """Root endpoint - API information."""
    settings = get_settings()
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "operational",
        "docs": "/docs",
    }


@app.get("/health", tags=["health"])
async def health_check():
    """
    Health check endpoint for container orchestration.
    Returns service status and component health.
    """
    health_status = {
        "status": "healthy",
        "components": {
            "api": "up",
            "database": "unknown",
            "ai_service": "mock",
        },
    }

    try:
        # Check database connection
        cosmos = await get_cosmos_service()
        if cosmos.client:
            health_status["components"]["database"] = "up"
        else:
            health_status["components"]["database"] = "down"
            health_status["status"] = "degraded"
    except Exception:
        health_status["components"]["database"] = "down"
        health_status["status"] = "degraded"

    return health_status


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
