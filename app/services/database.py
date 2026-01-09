"""
MongoDB Database Service for CogniAdapt
Handles all database operations using MongoDB Atlas via motor (async driver).
Replaces CosmosService.
Includes an in-memory fallback for development/testing when MongoDB is not available.
"""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from app.core.config import Settings, get_settings
from app.models.course import Course
from app.models.progress import Progress
from app.models.user import User

logger = logging.getLogger(__name__)


class MongoDBService:
    """
    Singleton service for MongoDB operations using motor async driver.
    Implemented to be API-compatible with the previous CosmosService.
    """

    _instance: Optional["MongoDBService"] = None
    _initialized: bool = False

    def __new__(cls, settings: Settings) -> "MongoDBService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, settings: Settings) -> None:
        if self._initialized:
            return

        self.settings = settings
        self.client: Optional[AsyncIOMotorClient] = None
        self.database: Optional[AsyncIOMotorDatabase] = None
        
        # Fallback mechanism
        self.is_offline = False
        self._mock_data: Dict[str, Dict[str, Any]] = {
            "users": {},
            "courses": {},
            "progress": {}
        }
        
        self._initialized = True

    async def initialize(self) -> None:
        """
        Initialize the MongoDB client and database.
        If connection fails, switches to in-memory mock mode.
        """
        if not self.settings.mongo_uri:
            logger.warning("MONGO_URI not set - Switching to in-memory mock mode")
            self.is_offline = True
            return

        try:
            # Set a low server selection timeout for faster failover
            self.client = AsyncIOMotorClient(
                self.settings.mongo_uri, 
                serverSelectionTimeoutMS=2000
            )
            self.database = self.client[self.settings.mongo_database]
            
            # Test connection
            await self.client.admin.command("ping")
            logger.info(f"MongoDB connected successfully to database: {self.settings.mongo_database}")
            self.is_offline = False

        except (ConnectionFailure, ServerSelectionTimeoutError, Exception) as e:
            logger.warning(f"Failed to connect to MongoDB ({str(e)}). Switching to in-memory mock mode.")
            self.is_offline = True
            self.client = None
            self.database = None

    async def close(self) -> None:
        """Close the MongoDB client connection."""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")

    def get_collection(self, collection_name: str):
        if self.is_offline:
            raise RuntimeError("Cannot get collection in offline mode")
        
        if self.database is None:
            raise RuntimeError("MongoDB not initialized - call initialize() first")
        return self.database[collection_name]

    # ==================== COURSE OPERATIONS ====================

    async def create_course(self, course: Course) -> Course:
        course_dict = course.model_dump()
        
        if self.is_offline:
            self._mock_data["courses"][course.id] = course_dict
            logger.info(f"[MOCK] Created course: {course.id}")
            return course

        try:
            collection = self.get_collection("courses")
            await collection.insert_one(course_dict)
            logger.info(f"Created course: {course.id}")
            return course

        except Exception as e:
            logger.error(f"Failed to create course: {e}")
            raise

    async def get_course(self, course_id: str) -> Optional[Course]:
        if self.is_offline:
            data = self._mock_data["courses"].get(course_id)
            return Course(**data) if data else None

        try:
            collection = self.get_collection("courses")
            doc = await collection.find_one({"id": course_id})
            if doc:
                return Course(**doc)
            return None

        except Exception as e:
            logger.error(f"Failed to get course {course_id}: {e}")
            raise

    async def list_courses_by_user(self, user_id: str) -> List[Course]:
        if self.is_offline:
            courses = [
                Course(**data) 
                for data in self._mock_data["courses"].values() 
                if data.get("user_id") == user_id
            ]
            return courses

        try:
            collection = self.get_collection("courses")
            cursor = collection.find({"user_id": user_id})
            courses = []
            async for doc in cursor:
                courses.append(Course(**doc))
            return courses

        except Exception as e:
            logger.error(f"Failed to list courses for user {user_id}: {e}")
            raise

    async def delete_course(self, course_id: str, partition_key: str = None) -> bool:
        # Note: partition_key arg kept for API compatibility with CosmosService
        if self.is_offline:
            if course_id in self._mock_data["courses"]:
                del self._mock_data["courses"][course_id]
                logger.info(f"[MOCK] Deleted course: {course_id}")
                return True
            return False

        try:
            collection = self.get_collection("courses")
            result = await collection.delete_one({"id": course_id})
            if result.deleted_count > 0:
                logger.info(f"Deleted course: {course_id}")
                return True
            else:
                logger.warning(f"Course not found for deletion: {course_id}")
                return False

        except Exception as e:
            logger.error(f"Failed to delete course {course_id}: {e}")
            raise

    # ==================== PROGRESS OPERATIONS ====================

    async def create_progress(self, progress: Progress) -> Progress:
        progress_dict = progress.model_dump()
        
        if self.is_offline:
            self._mock_data["progress"][progress.id] = progress_dict
            logger.info(f"[MOCK] Created progress: {progress.id}")
            return progress

        try:
            collection = self.get_collection("progress")
            await collection.insert_one(progress_dict)
            logger.info(f"Created progress: {progress.id}")
            return progress

        except Exception as e:
            logger.error(f"Failed to create progress: {e}")
            raise

    async def get_progress(self, user_id: str, course_id: str) -> Optional[Progress]:
        if self.is_offline:
            # Need to search for matching user_id and course_id
            for data in self._mock_data["progress"].values():
                if data.get("user_id") == user_id and data.get("course_id") == course_id:
                    return Progress(**data)
            return None

        try:
            collection = self.get_collection("progress")
            doc = await collection.find_one({"user_id": user_id, "course_id": course_id})
            if doc:
                return Progress(**doc)
            return None

        except Exception as e:
            logger.error(f"Failed to get progress for user {user_id}, course {course_id}: {e}")
            raise

    async def update_progress(self, progress: Progress) -> Progress:
        progress.updated_at = datetime.utcnow()
        progress_dict = progress.model_dump()
        
        if self.is_offline:
            self._mock_data["progress"][progress.id] = progress_dict
            logger.info(f"[MOCK] Updated progress: {progress.id}")
            return progress

        try:
            collection = self.get_collection("progress")
            await collection.replace_one({"id": progress.id}, progress_dict)
            logger.info(f"Updated progress: {progress.id}")
            return progress

        except Exception as e:
            logger.error(f"Failed to update progress {progress.id}: {e}")
            raise

    # ==================== USER OPERATIONS ====================

    async def create_user(self, user: User) -> User:
        user_dict = user.model_dump()
        
        if self.is_offline:
            # Use email as key or ID? ID is key for access
            self._mock_data["users"][user.id] = user_dict
            logger.info(f"[MOCK] Created user: {user.id}")
            return user

        try:
            collection = self.get_collection("users")
            await collection.insert_one(user_dict)
            logger.info(f"Created user: {user.id}")
            return user
        except Exception as e:
            logger.error(f"Failed to create user {user.id}: {e}")
            raise

    async def get_user(self, user_id: str) -> Optional[User]:
        if self.is_offline:
            data = self._mock_data["users"].get(user_id)
            return User(**data) if data else None

        try:
            collection = self.get_collection("users")
            doc = await collection.find_one({"id": user_id})
            if doc:
                return User(**doc)
            return None
        except Exception as e:
            logger.error(f"Failed to get user {user_id}: {e}")
            raise

    async def get_user_by_email(self, email: str) -> Optional[User]:
        if self.is_offline:
            for data in self._mock_data["users"].values():
                if data.get("email") == email:
                    return User(**data)
            return None

        try:
            collection = self.get_collection("users")
            doc = await collection.find_one({"email": email})
            if doc:
                return User(**doc)
            return None
        except Exception as e:
            logger.error(f"Failed to get user by email {email}: {e}")
            raise


# Dependency injection helper
_mongodb_service: Optional[MongoDBService] = None


async def get_mongodb_service() -> MongoDBService:
    """
    FastAPI dependency that returns the MongoDBService singleton.
    Ensures the service is initialized before use.
    """
    global _mongodb_service
    if _mongodb_service is None:
        settings = get_settings()
        _mongodb_service = MongoDBService(settings)
        await _mongodb_service.initialize()
    return _mongodb_service


async def close_mongodb_service() -> None:
    """Close the MongoDB connection on application shutdown."""
    global _mongodb_service
    if _mongodb_service:
        await _mongodb_service.close()
        _mongodb_service = None
