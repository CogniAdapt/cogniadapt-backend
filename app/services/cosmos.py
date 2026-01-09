"""
Cosmos DB Service for CogniAdapt
Handles all database operations using Azure Cosmos DB NoSQL API.
"""

import logging
from datetime import datetime
from typing import Optional

from azure.cosmos.aio import CosmosClient
from azure.cosmos import PartitionKey
from azure.cosmos.exceptions import CosmosResourceNotFoundError

from app.core.config import Settings, get_settings
from app.models.course import Course, GraphData
from app.models.progress import Progress
from app.models.user import User

logger = logging.getLogger(__name__)


class CosmosService:
    """
    Singleton service for Azure Cosmos DB operations.
    Uses async methods for non-blocking database access.
    """

    _instance: Optional["CosmosService"] = None
    _initialized: bool = False

    def __new__(cls, settings: Settings) -> "CosmosService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, settings: Settings) -> None:
        if self._initialized:
            return

        self.settings = settings
        self.client: Optional[CosmosClient] = None
        self.database = None
        self.courses_container = None
        self.users_container = None
        self.progress_container = None
        self._initialized = True

    async def initialize(self) -> None:
        """
        Initialize the Cosmos DB client and containers.
        Should be called once during application startup.
        """
        try:
            self.client = CosmosClient(
                url=self.settings.azure_cosmos_endpoint,
                credential=self.settings.azure_cosmos_key,
            )

            # Get or create database
            self.database = await self.client.create_database_if_not_exists(
                id=self.settings.azure_cosmos_database
            )

            # Get or create containers with partition keys
            self.courses_container = (
                await self.database.create_container_if_not_exists(
                    id=self.settings.cosmos_courses_container,
                    partition_key=PartitionKey(path="/partition_key"),
                )
            )

            self.users_container = await self.database.create_container_if_not_exists(
                id=self.settings.cosmos_users_container,
                partition_key=PartitionKey(path="/partition_key"),
            )

            self.progress_container = (
                await self.database.create_container_if_not_exists(
                    id=self.settings.cosmos_progress_container,
                    partition_key=PartitionKey(path="/partition_key"),
                )
            )

            logger.info("Cosmos DB initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Cosmos DB: {e}")
            raise

    async def close(self) -> None:
        """Close the Cosmos DB client connection."""
        if self.client:
            await self.client.close()
            logger.info("Cosmos DB connection closed")

    # ==================== COURSE OPERATIONS ====================

    async def create_course(self, course: Course) -> Course:
        """
        Create a new course document in Cosmos DB.

        Args:
            course: The course object to persist

        Returns:
            The created course with any server-side modifications
        """
        try:
            course_dict = course.model_dump()
            # Convert datetime to ISO strings for Cosmos DB
            course_dict["created_at"] = course.created_at.isoformat()
            course_dict["updated_at"] = course.updated_at.isoformat()

            result = await self.courses_container.create_item(body=course_dict)
            logger.info(f"Created course: {course.id}")
            return Course(**result)

        except Exception as e:
            logger.error(f"Failed to create course {course.id}: {e}")
            raise

    async def get_course(self, course_id: str, partition_key: str) -> Optional[Course]:
        """
        Retrieve a course by ID.

        Args:
            course_id: The unique course identifier
            partition_key: The partition key (topic category)

        Returns:
            The course if found, None otherwise
        """
        try:
            result = await self.courses_container.read_item(
                item=course_id, partition_key=partition_key
            )
            return Course(**result)

        except CosmosResourceNotFoundError:
            logger.warning(f"Course not found: {course_id}")
            return None

        except Exception as e:
            logger.error(f"Failed to get course {course_id}: {e}")
            raise

    async def update_course(self, course: Course) -> Course:
        """
        Update an existing course document.

        Args:
            course: The course object with updated fields

        Returns:
            The updated course
        """
        try:
            course.updated_at = datetime.utcnow()
            course_dict = course.model_dump()
            course_dict["created_at"] = course.created_at.isoformat()
            course_dict["updated_at"] = course.updated_at.isoformat()

            result = await self.courses_container.replace_item(
                item=course.id, body=course_dict
            )
            logger.info(f"Updated course: {course.id}")
            return Course(**result)

        except Exception as e:
            logger.error(f"Failed to update course {course.id}: {e}")
            raise

    async def list_courses_by_user(self, user_id: str) -> list[Course]:
        """
        List all courses created by a specific user.

        Args:
            user_id: The user's identifier

        Returns:
            List of courses
        """
        try:
            query = "SELECT * FROM c WHERE c.user_id = @user_id"
            parameters = [{"name": "@user_id", "value": user_id}]

            items = self.courses_container.query_items(
                query=query, parameters=parameters
            )

            courses = []
            async for item in items:
                courses.append(Course(**item))

            return courses

        except Exception as e:
            logger.error(f"Failed to list courses for user {user_id}: {e}")
            raise

    async def delete_course(self, course_id: str, partition_key: str) -> bool:
        """
        Delete a course document.

        Args:
            course_id: The course identifier
            partition_key: The partition key

        Returns:
            True if deleted successfully
        """
        try:
            await self.courses_container.delete_item(
                item=course_id, partition_key=partition_key
            )
            logger.info(f"Deleted course: {course_id}")
            return True

        except CosmosResourceNotFoundError:
            logger.warning(f"Course not found for deletion: {course_id}")
            return False

        except Exception as e:
            logger.error(f"Failed to delete course {course_id}: {e}")
            raise

    # ==================== PROGRESS OPERATIONS ====================

    async def create_progress(self, progress: Progress) -> Progress:
        """
        Create a new progress document for tracking user's course state.

        Args:
            progress: The progress object to persist

        Returns:
            The created progress document
        """
        try:
            progress_dict = progress.model_dump()
            progress_dict["created_at"] = progress.created_at.isoformat()
            progress_dict["updated_at"] = progress.updated_at.isoformat()

            # Convert history entries timestamps
            for entry in progress_dict.get("history", []):
                if isinstance(entry.get("timestamp"), datetime):
                    entry["timestamp"] = entry["timestamp"].isoformat()

            result = await self.progress_container.create_item(body=progress_dict)
            logger.info(f"Created progress: {progress.id}")
            return Progress(**result)

        except Exception as e:
            logger.error(f"Failed to create progress {progress.id}: {e}")
            raise

    async def get_progress(
        self, user_id: str, course_id: str
    ) -> Optional[Progress]:
        """
        Retrieve progress for a specific user and course.

        Args:
            user_id: The user identifier
            course_id: The course identifier

        Returns:
            The progress document if found
        """
        try:
            progress_id = f"progress_{user_id}_{course_id}"
            partition_key = user_id

            result = await self.progress_container.read_item(
                item=progress_id, partition_key=partition_key
            )
            return Progress(**result)

        except CosmosResourceNotFoundError:
            logger.info(f"Progress not found for user {user_id}, course {course_id}")
            return None

        except Exception as e:
            logger.error(f"Failed to get progress: {e}")
            raise

    async def update_progress(self, progress: Progress) -> Progress:
        """
        Update an existing progress document.

        Args:
            progress: The progress object with updated fields

        Returns:
            The updated progress document
        """
        try:
            progress.updated_at = datetime.utcnow()
            progress_dict = progress.model_dump()
            progress_dict["created_at"] = progress.created_at.isoformat()
            progress_dict["updated_at"] = progress.updated_at.isoformat()

            # Convert history entries timestamps
            for entry in progress_dict.get("history", []):
                if isinstance(entry.get("timestamp"), datetime):
                    entry["timestamp"] = entry["timestamp"].isoformat()

            result = await self.progress_container.replace_item(
                item=progress.id, body=progress_dict
            )
            logger.info(f"Updated progress: {progress.id}")
            return Progress(**result)

        except Exception as e:
            logger.error(f"Failed to update progress {progress.id}: {e}")
            raise

    # ==================== USER OPERATIONS ====================

    async def create_user(self, user: User) -> User:
        """
        Create a new user document.

        Args:
            user: The user object to persist

        Returns:
            The created user
        """
        try:
            user_dict = user.model_dump()
            user_dict["created_at"] = user.created_at.isoformat()
            user_dict["updated_at"] = user.updated_at.isoformat()

            result = await self.users_container.create_item(body=user_dict)
            logger.info(f"Created user: {user.id}")
            return User(**result)

        except Exception as e:
            logger.error(f"Failed to create user {user.id}: {e}")
            raise

    async def get_user(self, user_id: str) -> Optional[User]:
        """
        Retrieve a user by ID.

        Args:
            user_id: The user identifier

        Returns:
            The user if found
        """
        try:
            result = await self.users_container.read_item(
                item=user_id, partition_key=user_id
            )
            return User(**result)

        except CosmosResourceNotFoundError:
            logger.warning(f"User not found: {user_id}")
            return None

        except Exception as e:
            logger.error(f"Failed to get user {user_id}: {e}")
            raise

    async def get_user_by_email(self, email: str) -> Optional[User]:
        """
        Retrieve a user by email (cross-partition query).

        Args:
            email: The user's email

        Returns:
            The user if found
        """
        try:
            query = "SELECT * FROM c WHERE c.email = @email"
            parameters = [{"name": "@email", "value": email}]

            items = self.users_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True,
            )

            async for item in items:
                return User(**item)

            return None

        except Exception as e:
            logger.error(f"Failed to get user by email {email}: {e}")
            raise


# Dependency injection helper
_cosmos_service: Optional[CosmosService] = None


async def get_cosmos_service() -> CosmosService:
    """
    FastAPI dependency that returns the CosmosService singleton.
    Ensures the service is initialized before use.
    """
    global _cosmos_service
    if _cosmos_service is None:
        settings = get_settings()
        _cosmos_service = CosmosService(settings)
        await _cosmos_service.initialize()
    return _cosmos_service


async def close_cosmos_service() -> None:
    """Close the Cosmos DB connection on application shutdown."""
    global _cosmos_service
    if _cosmos_service:
        await _cosmos_service.close()
        _cosmos_service = None
