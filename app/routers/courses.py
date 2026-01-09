"""
Courses Router - The Generator Engine
Handles course creation and DAG generation endpoints.
"""

import logging
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status

from app.models.course import (
    Course,
    CourseCreate,
    CourseResponse,
    GraphData,
    LearningPathMode,
)
from app.models.progress import Progress, NodeState
from app.services.cosmos import CosmosService, get_cosmos_service
from app.services.database import MongoDBService, get_mongodb_service
from app.services.ai_generator import AIGeneratorService, get_ai_generator_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/courses", tags=["courses"])


@router.post(
    "/generate",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a new learning course",
    description="""
    Creates a new course by breaking down a topic into a Directed Acyclic Graph (DAG)
    of concepts. The AI analyzes the topic and generates:
    - Nodes: Individual concepts to learn
    - Edges: Dependencies between concepts (what to learn first)
    
    The first node(s) with no prerequisites are automatically unlocked.
    """,
)
async def generate_course(
    request: CourseCreate,
    cosmos: CosmosService = Depends(get_cosmos_service),
    mongodb: MongoDBService = Depends(get_mongodb_service),
    ai_service: AIGeneratorService = Depends(get_ai_generator_service),
) -> CourseResponse:
    """
    Generate a new course DAG from a topic.

    Process:
    1. Extracts text from PDF (if present)
    2. Calls AI to generate the dependency graph
    3. Saves the DAG to Cosmos DB
    4. Initializes user progress (unlocks first nodes)
    """
    try:
        logger.info(f"Generating course for topic: {request.topic}")

        # Generate the dependency graph using AI
        graph_data = await ai_service.generate_dependency_graph(
            topic=request.topic,
            learning_path_mode=request.learning_path_mode.value,
            additional_context=request.file_content,
        )

        # Create unique course ID
        course_id = f"course_{uuid.uuid4().hex[:12]}"

        # Extract partition key from topic (first word, lowercase)
        partition_key = request.topic.split()[0].lower()

        # Create the course document
        course = Course(
            id=course_id,
            partition_key=partition_key,
            topic=request.topic,
            user_id=request.user_id,
            learning_path_mode=request.learning_path_mode,
            graph_data=graph_data,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        # Save to database (prioritize MongoDB if available)
        if mongodb.client is not None:
            course_dict = course.model_dump()
            course_dict["created_at"] = course.created_at.isoformat()
            course_dict["updated_at"] = course.updated_at.isoformat()
            saved_course_dict = await mongodb.create_course(course_dict)
            saved_course = Course(**saved_course_dict)
        else:
            # Fall back to Cosmos DB
            saved_course = await cosmos.create_course(course)

        # Initialize progress if user_id is provided
        if request.user_id:
            await _initialize_progress(
                cosmos, mongodb, request.user_id, course_id, graph_data
            )

        logger.info(f"Course created successfully: {course_id}")

        return CourseResponse(
            id=saved_course.id,
            topic=saved_course.topic,
            learning_path_mode=saved_course.learning_path_mode,
            graph_data=saved_course.graph_data,
            created_at=saved_course.created_at,
            message="Course generated successfully. First concepts unlocked.",
        )

    except Exception as e:
        logger.error(f"Failed to generate course: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate course: {str(e)}",
        )


@router.get(
    "/{course_id}",
    response_model=CourseResponse,
    summary="Get course by ID",
    description="Retrieve a course's complete DAG structure by its ID.",
)
async def get_course(
    course_id: str,
    partition_key: Optional[str] = None,
    cosmos: CosmosService = Depends(get_cosmos_service),
    mongodb: MongoDBService = Depends(get_mongodb_service),
) -> CourseResponse:
    """
    Retrieve a course by its ID.
    
    Prioritizes MongoDB, falls back to Cosmos DB if not found.
    """
    try:
        course = None
        
        # Try MongoDB first (Guerrilla Stack)
        if mongodb.client is not None:
            try:
                course = await mongodb.get_course(course_id)
            except Exception as e:
                logger.warning(f"MongoDB lookup failed: {e}, trying Cosmos")
        
        # Fall back to Cosmos DB
        if course is None:
            if partition_key is None:
                course = await _find_course_by_id(cosmos, course_id)
            else:
                course = await cosmos.get_course(course_id, partition_key)

        if course is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Course not found: {course_id}",
            )

        # Convert course_dict to Course model if needed
        if isinstance(course, dict):
            course = Course(**course)

        return CourseResponse(
            id=course.id,
            topic=course.topic,
            learning_path_mode=course.learning_path_mode,
            graph_data=course.graph_data,
            created_at=course.created_at,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get course {course_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve course: {str(e)}",
        )


@router.get(
    "",
    response_model=list[CourseResponse],
    summary="List user's courses",
    description="Retrieve all courses created by a specific user.",
)
async def list_courses(
    user_id: str,
    cosmos: CosmosService = Depends(get_cosmos_service),
    mongodb: MongoDBService = Depends(get_mongodb_service),
) -> list[CourseResponse]:
    """
    List all courses for a given user.
    Prioritizes MongoDB, falls back to Cosmos DB.
    """
    try:
        courses = []
        
        # Try MongoDB first (Guerrilla Stack)
        if mongodb.client is not None:
            try:
                courses = await mongodb.list_courses_by_user(user_id)
            except Exception as e:
                logger.warning(f"MongoDB list failed: {e}, trying Cosmos")
                courses = []
        
        # Fall back to Cosmos DB if MongoDB failed or no client
        if not courses and cosmos.courses_container:
            try:
                cosmos_courses = await cosmos.list_courses_by_user(user_id)
                courses = [c.model_dump() if hasattr(c, 'model_dump') else c for c in cosmos_courses]
            except Exception as e:
                logger.warning(f"Cosmos list also failed: {e}")

        return [
            CourseResponse(
                id=c.get("id") if isinstance(c, dict) else c.id,
                topic=c.get("topic") if isinstance(c, dict) else c.topic,
                learning_path_mode=c.get("learning_path_mode") if isinstance(c, dict) else c.learning_path_mode,
                graph_data=c.get("graph_data") if isinstance(c, dict) else c.graph_data,
                created_at=c.get("created_at") if isinstance(c, dict) else c.created_at,
            )
            for c in courses
        ]

    except Exception as e:
        logger.error(f"Failed to list courses for user {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list courses: {str(e)}",
        )


@router.delete(
    "/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a course",
    description="Delete a course and its associated data.",
)
async def delete_course(
    course_id: str,
    partition_key: str,
    cosmos: CosmosService = Depends(get_cosmos_service),
) -> None:
    """
    Delete a course by ID.
    """
    try:
        deleted = await cosmos.delete_course(course_id, partition_key)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Course not found: {course_id}",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete course {course_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete course: {str(e)}",
        )


# Helper Functions


async def _initialize_progress(
    cosmos: CosmosService,
    mongodb: MongoDBService,
    user_id: str,
    course_id: str,
    graph_data: GraphData,
) -> Progress:
    """
    Initialize a user's progress for a new course.
    Unlocks all nodes that have no prerequisites (root nodes).
    """
    # Find root nodes (nodes that are not targets of any edge)
    target_nodes = {edge.target for edge in graph_data.edges}
    root_nodes = [
        node.id for node in graph_data.nodes if node.id not in target_nodes
    ]

    # Initialize node states
    node_states = {}
    for node in graph_data.nodes:
        if node.id in root_nodes:
            node_states[node.id] = NodeState.UNLOCKED.value
        else:
            node_states[node.id] = NodeState.LOCKED.value

    # Set the first root node as current
    current_node = root_nodes[0] if root_nodes else None

    progress = Progress(
        id=f"progress_{user_id}_{course_id}",
        partition_key=user_id,
        user_id=user_id,
        course_id=course_id,
        node_states=node_states,
        current_node=current_node,
        history=[],
        total_mastered=0,
        completion_percentage=0.0,
    )

    # Save to MongoDB if available, otherwise Cosmos
    if mongodb.client is not None:
        progress_dict = progress.model_dump()
        progress_dict["created_at"] = progress.created_at.isoformat()
        progress_dict["updated_at"] = progress.updated_at.isoformat()
        await mongodb.create_progress(progress_dict)
    else:
        await cosmos.create_progress(progress)

    return progress


async def _find_course_by_id(cosmos: CosmosService, course_id: str) -> Optional[Course]:
    """Find a course by ID using cross-partition query."""
    try:
        if cosmos.courses_container is None:
            return None
            
        query = "SELECT * FROM c WHERE c.id = @course_id"
        parameters = [{"name": "@course_id", "value": course_id}]

        items = cosmos.courses_container.query_items(
            query=query,
            parameters=parameters,
            enable_cross_partition_query=True,
        )

        async for item in items:
            return Course(**item)

        return None

    except Exception as e:
        logger.error(f"Cross-partition query failed: {e}")
        return None
