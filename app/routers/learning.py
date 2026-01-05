"""
Learning Router - The Learning Engine
Handles content delivery, quiz grading, and progress tracking.
"""

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.models.course import (
    NodeContentRequest,
    NodeContentResponse,
    QuizAttempt,
    QuizResult,
)
from app.models.progress import HistoryEntry, NodeState, Progress, ProgressResponse
from app.services.cosmos import CosmosService, get_cosmos_service
from app.services.database import MongoDBService, get_mongodb_service
from app.services.ai_generator import AIGeneratorService, get_ai_generator_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/courses", tags=["learning"])


# In-memory content cache (replace with Redis in production)
_content_cache: dict[str, dict] = {}


@router.get(
    "/{course_id}/nodes/{node_id}/content",
    response_model=NodeContentResponse,
    summary="Get learning content for a node",
    description="""
    Retrieves or generates adaptive learning content for a specific concept node.
    Content is cached after first generation to reduce latency.
    
    Supports accessibility modes:
    - visual: Standard text with visual descriptions
    - audio: Conversational style optimized for TTS
    - simplified_text: Shorter sentences, simpler vocabulary
    """,
)
async def get_node_content(
    course_id: str,
    node_id: str,
    accessibility_mode: str = Query(
        default="visual",
        description="Content format preference",
    ),
    user_id: Optional[str] = Query(default=None),
    cosmos: CosmosService = Depends(get_cosmos_service),
    mongodb: MongoDBService = Depends(get_mongodb_service),
    ai_service: AIGeneratorService = Depends(get_ai_generator_service),
) -> NodeContentResponse:
    """
    Get or generate content for a node.

    Process:
    1. Check if content exists in cache
    2. If not, generate using AI with accessibility adaptations
    3. Cache the result for future requests
    """
    try:
        # Create cache key
        cache_key = f"{course_id}:{node_id}:{accessibility_mode}"

        # Check cache first
        if cache_key in _content_cache:
            logger.info(f"Cache hit for node content: {cache_key}")
            cached = _content_cache[cache_key]
            return NodeContentResponse(
                node_id=node_id,
                heading=cached["heading"],
                analogy=cached.get("analogy"),
                core_definition=cached["core_definition"],
                summary=cached["summary"],
                audio_url=cached.get("audio_url"),
            )

        # Find the course and node
        course = await _find_course_by_id(cosmos, course_id)
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Course not found: {course_id}",
            )

        # Find the specific node
        node = next(
            (n for n in course.graph_data.nodes if n.id == node_id), None
        )
        if not node:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Node not found: {node_id}",
            )

        # Get prerequisite nodes for context
        prerequisites = _get_prerequisite_labels(
            node_id, course.graph_data.nodes, course.graph_data.edges
        )

        # Generate content using AI
        content = await ai_service.generate_node_content(
            concept=node.label,
            prerequisites=prerequisites,
            accessibility_mode=accessibility_mode,
        )

        # Cache the result
        _content_cache[cache_key] = content

        logger.info(f"Generated and cached content for node: {node_id}")

        return NodeContentResponse(
            node_id=node_id,
            heading=content["heading"],
            analogy=content.get("analogy"),
            core_definition=content["core_definition"],
            summary=content["summary"],
            audio_url=content.get("audio_url"),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get node content: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get content: {str(e)}",
        )


@router.post(
    "/{course_id}/nodes/{node_id}/quiz/attempt",
    response_model=QuizResult,
    summary="Submit a quiz answer",
    description="""
    Submit an answer for the current node's quiz.
    
    The Dependency Engine:
    - IF PASS: Node marked as 'Mastered', child nodes are unlocked
    - IF FAIL: Triggers 'Micro-Repair' - generates remedial content
              connecting parent concepts to the current error
    """,
)
async def attempt_quiz(
    course_id: str,
    node_id: str,
    attempt: QuizAttempt,
    user_id: str = Query(..., description="User attempting the quiz"),
    cosmos: CosmosService = Depends(get_cosmos_service),
    mongodb: MongoDBService = Depends(get_mongodb_service),
    ai_service: AIGeneratorService = Depends(get_ai_generator_service),
) -> QuizResult:
    """
    Grade a quiz attempt and update progress.

    The Micro-Repair Logic:
    1. Grade the answer using AI
    2. IF PASS: Mark node as mastered, unlock children
    3. IF FAIL: Find parent nodes and generate remedial content
    """
    try:
        # Get the course
        course = await _find_course_by_id(cosmos, course_id)
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Course not found: {course_id}",
            )

        # Find the node
        node = next(
            (n for n in course.graph_data.nodes if n.id == node_id), None
        )
        if not node:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Node not found: {node_id}",
            )

        # Get user's progress
        progress = await cosmos.get_progress(user_id, course_id)
        if not progress:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No progress found. Start the course first.",
            )

        # Check if node is unlocked
        if progress.node_states.get(node_id) == NodeState.LOCKED.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This node is locked. Complete prerequisites first.",
            )

        # Grade the answer using AI
        grading_result = await ai_service.grade_quiz_answer(
            concept=node.label,
            expected_understanding=node.description or node.label,
            student_answer=attempt.answer,
        )

        # Process result
        if grading_result["passed"]:
            # Mark as mastered
            progress.node_states[node_id] = NodeState.MASTERED.value
            progress.total_mastered += 1

            # Find and unlock child nodes
            unlocked_nodes = _unlock_child_nodes(
                node_id, course.graph_data.edges, progress.node_states
            )

            # Calculate completion percentage
            total_nodes = len(course.graph_data.nodes)
            progress.completion_percentage = (
                progress.total_mastered / total_nodes
            ) * 100

            # Add to history
            progress.history.append(
                HistoryEntry(
                    node_id=node_id,
                    action="quiz_passed",
                    quiz_score=grading_result["score"],
                    timestamp=datetime.utcnow(),
                )
            )

            # Update current node to first unlocked child
            if unlocked_nodes:
                progress.current_node = unlocked_nodes[0]

            # Save progress to MongoDB first, fallback to Cosmos
            if mongodb.client is not None:
                progress_dict = progress.model_dump()
                progress_dict["created_at"] = progress.created_at.isoformat()
                progress_dict["updated_at"] = progress.updated_at.isoformat()
                try:
                    await mongodb.update_progress(progress.id, progress_dict)
                except Exception as e:
                    logger.warning(f"MongoDB update failed: {e}, using Cosmos")
                    await cosmos.update_progress(progress)
            else:
                await cosmos.update_progress(progress)

            return QuizResult(
                passed=True,
                score=grading_result["score"],
                feedback=grading_result["feedback"],
                status="mastered",
                unlocked_nodes=unlocked_nodes,
            )

        else:
            # FAIL - Trigger Micro-Repair
            # Find parent nodes for remedial content
            parent_nodes = _get_parent_node_ids(
                node_id, course.graph_data.edges
            )

            # Generate remedial content
            remedial_content = await _generate_remedial_content(
                ai_service,
                node,
                parent_nodes,
                course.graph_data.nodes,
                grading_result.get("misconceptions", []),
            )

            # Add to history
            progress.history.append(
                HistoryEntry(
                    node_id=node_id,
                    action="quiz_failed",
                    quiz_score=grading_result["score"],
                    timestamp=datetime.utcnow(),
                    details="Micro-repair triggered",
                )
            )

            # Save progress to MongoDB first, fallback to Cosmos
            if mongodb.client is not None:
                progress_dict = progress.model_dump()
                progress_dict["created_at"] = progress.created_at.isoformat()
                progress_dict["updated_at"] = progress.updated_at.isoformat()
                try:
                    await mongodb.update_progress(progress.id, progress_dict)
                except Exception as e:
                    logger.warning(f"MongoDB update failed: {e}, using Cosmos")
                    await cosmos.update_progress(progress)
            else:
                await cosmos.update_progress(progress)

            return QuizResult(
                passed=False,
                score=grading_result["score"],
                feedback=grading_result["feedback"],
                status="needs_repair",
                remedial_content=remedial_content,
                unlocked_nodes=[],
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to process quiz attempt: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process quiz: {str(e)}",
        )


@router.get(
    "/{course_id}/progress",
    response_model=ProgressResponse,
    summary="Get user's course progress",
    description="Retrieve the current learning state for a user in a course.",
)
async def get_progress(
    course_id: str,
    user_id: str = Query(..., description="User ID"),
    cosmos: CosmosService = Depends(get_cosmos_service),
    mongodb: MongoDBService = Depends(get_mongodb_service),
) -> ProgressResponse:
    """
    Get a user's progress in a specific course.
    Tries MongoDB first, falls back to Cosmos.
    """
    try:
        progress = None
        
        # Try MongoDB first
        if mongodb.client is not None:
            try:
                progress_dict = await mongodb.get_progress(user_id, course_id)
                if progress_dict:
                    progress = Progress(**progress_dict)
            except Exception as e:
                logger.warning(f"MongoDB progress lookup failed: {e}, trying Cosmos")
        
        # Fall back to Cosmos
        if progress is None:
            progress = await cosmos.get_progress(user_id, course_id)

        if not progress:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Progress not found. Generate a course first.",
            )

        # Get the course to find next available nodes
        course = await _find_course_by_id(cosmos, course_id, mongodb)
        next_available = []

        if course:
            # Find unlocked nodes that aren't mastered
            next_available = [
                node_id
                for node_id, state in progress.node_states.items()
                if state == NodeState.UNLOCKED.value
            ]

        return ProgressResponse(
            user_id=progress.user_id,
            course_id=progress.course_id,
            current_node=progress.current_node,
            node_states=progress.node_states,
            total_mastered=progress.total_mastered,
            completion_percentage=progress.completion_percentage,
            next_available_nodes=next_available,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get progress: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get progress: {str(e)}",
        )


# Helper Functions


def _get_prerequisite_labels(
    node_id: str, nodes: list, edges: list
) -> list[str]:
    """Get labels of all prerequisite nodes for a given node."""
    parent_ids = {edge.source for edge in edges if edge.target == node_id}
    return [node.label for node in nodes if node.id in parent_ids]


def _get_parent_node_ids(node_id: str, edges: list) -> list[str]:
    """Get IDs of all parent nodes (prerequisites) for a given node."""
    return [edge.source for edge in edges if edge.target == node_id]


def _unlock_child_nodes(
    node_id: str, edges: list, node_states: dict
) -> list[str]:
    """
    Find and unlock all child nodes that now have all prerequisites mastered.

    Returns list of newly unlocked node IDs.
    """
    # Find direct children
    child_ids = [edge.target for edge in edges if edge.source == node_id]

    unlocked = []
    for child_id in child_ids:
        # Check if child is currently locked
        if node_states.get(child_id) != NodeState.LOCKED.value:
            continue

        # Check if all parents of this child are mastered
        parent_ids = [edge.source for edge in edges if edge.target == child_id]
        all_parents_mastered = all(
            node_states.get(pid) == NodeState.MASTERED.value
            for pid in parent_ids
        )

        if all_parents_mastered:
            node_states[child_id] = NodeState.UNLOCKED.value
            unlocked.append(child_id)

    return unlocked


async def _generate_remedial_content(
    ai_service: AIGeneratorService,
    failed_node,
    parent_ids: list[str],
    all_nodes: list,
    misconceptions: list[str],
) -> str:
    """
    Generate micro-lesson content to bridge the gap between
    prerequisites and the failed concept.
    """
    parent_labels = [
        node.label for node in all_nodes if node.id in parent_ids
    ]

    # For now, return a structured remedial message
    # TODO: Use AI to generate personalized remedial content
    if parent_labels:
        return (
            f"Let's review how {', '.join(parent_labels)} connects to "
            f"{failed_node.label}. "
            f"Focus on: {', '.join(misconceptions) if misconceptions else 'the core definition'}."
        )
    else:
        return (
            f"Let's revisit the foundations of {failed_node.label}. "
            f"Take your time with the core definition and analogy."
        )


async def _find_course_by_id(cosmos: CosmosService, course_id: str, mongodb: MongoDBService = None):
    """Find a course by ID using MongoDB first, fallback to Cosmos."""
    from app.models.course import Course
    
    # Try MongoDB first
    if mongodb and mongodb.client is not None:
        try:
            course_dict = await mongodb.get_course(course_id)
            if course_dict:
                return Course(**course_dict)
        except Exception as e:
            logger.warning(f"MongoDB course lookup failed: {e}")
    
    # Fall back to Cosmos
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
    except Exception:
        return None
