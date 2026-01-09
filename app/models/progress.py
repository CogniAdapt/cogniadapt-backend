"""
Progress Models for CogniAdapt
Tracks user state within a course's knowledge graph.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class NodeState(str, Enum):
    """State of a node for a specific user."""

    LOCKED = "locked"
    UNLOCKED = "unlocked"
    MASTERED = "mastered"
    NEEDS_REPAIR = "needs_repair"


class HistoryEntry(BaseModel):
    """
    Record of a user's interaction with a node.

    Attributes:
        node_id: The node that was interacted with
        action: Type of interaction (quiz_attempt, content_viewed, etc.)
        quiz_score: Score if this was a quiz attempt
        timestamp: When the interaction occurred
    """

    node_id: str = Field(..., description="Node identifier")
    action: str = Field(default="quiz_attempt", description="Type of interaction")
    quiz_score: Optional[int] = Field(None, ge=0, le=100, description="Quiz score")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    details: Optional[str] = Field(None, description="Additional context")


class Progress(BaseModel):
    """
    Progress document stored in Cosmos DB.
    Tracks a user's state within a specific course's knowledge graph.

    Attributes:
        id: Unique progress identifier (e.g., "progress_user123_courseXYZ")
        partition_key: Partition key for Cosmos DB
        user_id: The user this progress belongs to
        course_id: The course being tracked
        node_states: Dictionary mapping node IDs to their states
        current_node: The node the user is currently working on
        history: List of all interactions with the graph
        total_mastered: Count of mastered nodes
        completion_percentage: Overall course completion
        created_at: When tracking began
        updated_at: Last progress update
    """

    id: str = Field(..., description="Unique progress identifier")
    partition_key: str = Field(..., description="Cosmos DB partition key")
    user_id: str = Field(..., description="User identifier")
    course_id: str = Field(..., description="Course identifier")
    node_states: dict[str, str] = Field(
        default_factory=dict, description="Map of node_id -> state"
    )
    remedial_content: dict[str, str] = Field(
        default_factory=dict, description="Map of node_id -> remedial content"
    )
    current_node: Optional[str] = Field(None, description="Currently active node")
    history: list[HistoryEntry] = Field(
        default_factory=list, description="Interaction history"
    )
    total_mastered: int = Field(default=0, ge=0, description="Mastered node count")
    completion_percentage: float = Field(
        default=0.0, ge=0.0, le=100.0, description="Overall completion %"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        use_enum_values = True


class ProgressUpdate(BaseModel):
    """Request model for updating progress."""

    node_id: str = Field(..., description="Node to update")
    new_state: NodeState = Field(..., description="New state for the node")
    quiz_score: Optional[int] = Field(None, ge=0, le=100)


class ProgressResponse(BaseModel):
    """Response model for progress queries."""

    user_id: str
    course_id: str
    current_node: Optional[str]
    node_states: dict[str, str]
    total_mastered: int
    completion_percentage: float
    next_available_nodes: list[str] = Field(
        default_factory=list, description="Nodes ready to be unlocked"
    )
