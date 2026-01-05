"""
MongoDB Database Service for CogniAdapt (Guerrilla Stack)
Handles all database operations using MongoDB Atlas via motor (async driver).
"""

import logging
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class MongoDBService:
    """
    Singleton service for MongoDB operations using motor async driver.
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
        self._initialized = True

    async def initialize(self) -> None:
        """
        Initialize the MongoDB client and database.
        Should be called once during application startup.
        """
        if not self.settings.mongo_uri:
            logger.warning("MONGO_URI not set - MongoDB service will not be available")
            return

        try:
            self.client = AsyncIOMotorClient(self.settings.mongo_uri)
            self.database = self.client[self.settings.mongo_database]

            # Test connection
            await self.client.admin.command("ping")
            logger.info(f"MongoDB connected successfully to database: {self.settings.mongo_database}")

        except Exception as e:
            logger.error(f"Failed to initialize MongoDB: {e}")
            raise

    async def close(self) -> None:
        """Close the MongoDB client connection."""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")

    def get_collection(self, collection_name: str):
        """
        Get a MongoDB collection.

        Args:
            collection_name: Name of the collection (e.g., "courses", "progress", "users")

        Returns:
            AsyncIOMotorCollection
        """
        if self.database is None:
            raise RuntimeError("MongoDB not initialized - call initialize() first")
        return self.database[collection_name]

    # ==================== COURSE OPERATIONS ====================

    async def create_course(self, course_dict: dict) -> dict:
        """
        Create a new course document.

        Args:
            course_dict: Course data as dictionary

        Returns:
            The created course with MongoDB _id
        """
        try:
            collection = self.get_collection("courses")
            result = await collection.insert_one(course_dict)
            course_dict["_id"] = str(result.inserted_id)
            logger.info(f"Created course: {course_dict.get('id')}")
            return course_dict

        except Exception as e:
            logger.error(f"Failed to create course: {e}")
            raise

    async def get_course(self, course_id: str) -> Optional[dict]:
        """
        Retrieve a course by ID.

        Args:
            course_id: The unique course identifier

        Returns:
            The course document if found, None otherwise
        """
        try:
            collection = self.get_collection("courses")
            course = await collection.find_one({"id": course_id})
            if course:
                course["_id"] = str(course["_id"])
            return course

        except Exception as e:
            logger.error(f"Failed to get course {course_id}: {e}")
            raise

    async def list_courses_by_user(self, user_id: str) -> list[dict]:
        """
        List all courses created by a specific user.

        Args:
            user_id: The user's identifier

        Returns:
            List of course documents
        """
        try:
            collection = self.get_collection("courses")
            cursor = collection.find({"user_id": user_id})
            courses = []
            async for doc in cursor:
                doc["_id"] = str(doc["_id"])
                courses.append(doc)
            return courses

        except Exception as e:
            logger.error(f"Failed to list courses for user {user_id}: {e}")
            raise

    async def delete_course(self, course_id: str) -> bool:
        """
        Delete a course document.

        Args:
            course_id: The course identifier

        Returns:
            True if deleted successfully
        """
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

    async def create_progress(self, progress_dict: dict) -> dict:
        """
        Create a new progress document.

        Args:
            progress_dict: Progress data as dictionary

        Returns:
            The created progress document
        """
        try:
            collection = self.get_collection("progress")
            result = await collection.insert_one(progress_dict)
            progress_dict["_id"] = str(result.inserted_id)
            logger.info(f"Created progress: {progress_dict.get('id')}")
            return progress_dict

        except Exception as e:
            logger.error(f"Failed to create progress: {e}")
            raise

    async def get_progress(self, user_id: str, course_id: str) -> Optional[dict]:
        """
        Retrieve progress for a specific user and course.

        Args:
            user_id: The user identifier
            course_id: The course identifier

        Returns:
            The progress document if found
        """
        try:
            collection = self.get_collection("progress")
            progress = await collection.find_one({"user_id": user_id, "course_id": course_id})
            if progress:
                progress["_id"] = str(progress["_id"])
            return progress

        except Exception as e:
            logger.error(f"Failed to get progress for user {user_id}, course {course_id}: {e}")
            raise

    async def update_progress(self, progress_id: str, progress_dict: dict) -> dict:
        """
        Update an existing progress document.

        Args:
            progress_id: Progress document ID
            progress_dict: Updated progress data

        Returns:
            The updated progress document
        """
        try:
            collection = self.get_collection("progress")
            await collection.replace_one({"id": progress_id}, progress_dict)
            logger.info(f"Updated progress: {progress_id}")
            return progress_dict

        except Exception as e:
            logger.error(f"Failed to update progress {progress_id}: {e}")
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
