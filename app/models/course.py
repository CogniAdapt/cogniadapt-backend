"""
Course Models for CogniAdapt
Defines the structure for Knowledge Graphs (DAGs), Nodes, and Edges.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class NodeStatus(str, Enum):
    """Status of a node in the learning graph."""

    LOCKED = "locked"
    UNLOCKED = "unlocked"
    MASTERED = "mastered"


class Node(BaseModel):
    """
    Represents a single concept node in the knowledge graph.

    Attributes:
        id: Unique identifier for the node (e.g., "n1", "n2")
        label: Human-readable name of the concept
        description: Brief explanation of the concept
        tier: Depth level in the DAG (1 = foundational)
        status: Current learning status for the user
    """

    id: str = Field(..., description="Unique node identifier")
    label: str = Field(..., description="Concept name")
    description: Optional[str] = Field(None, description="Brief concept explanation")
    tier: int = Field(1, ge=1, description="Depth level in the graph")
    status: NodeStatus = Field(
        default=NodeStatus.LOCKED, description="Node learning status"
    )

    class Config:
        use_enum_values = True


class Edge(BaseModel):
    """
    Represents a directed edge (dependency) between two nodes.

    The edge flows from source -> target, meaning:
    "You must understand {source} before learning {target}"

    Attributes:
        source: ID of the prerequisite node
        target: ID of the dependent node
    """

    source: str = Field(..., description="Source node ID (prerequisite)")
    target: str = Field(..., description="Target node ID (dependent concept)")


class GraphData(BaseModel):
    """
    Encapsulates the complete graph structure (Adjacency List representation).

    Attributes:
        nodes: List of all concept nodes
        edges: List of all dependency edges
    """

    nodes: list[Node] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)


class LearningPathMode(str, Enum):
    """Learning path intensity modes."""

    FOUNDATION = "foundation"  # Basic understanding, depth limited to 3
    APPLICATION = "application"  # Practical focus
    MASTERY = "mastery"  # Deep dive, no depth limit


class Course(BaseModel):
    """
    Complete course document stored in Cosmos DB.

    Attributes:
        id: Unique course identifier
        partition_key: Partition key for Cosmos DB (topic category)
        topic: The main subject of the course
        user_id: ID of the user who created this course
        learning_path_mode: Depth/intensity of the learning path
        graph_data: The complete knowledge graph
        created_at: Timestamp of course creation
        updated_at: Timestamp of last update
    """

    id: str = Field(..., description="Unique course identifier")
    partition_key: str = Field(..., description="Cosmos DB partition key")
    topic: str = Field(..., description="Course topic/subject")
    user_id: Optional[str] = Field(None, description="Creator user ID")
    learning_path_mode: LearningPathMode = Field(
        default=LearningPathMode.FOUNDATION, description="Learning intensity"
    )
    graph_data: GraphData = Field(
        default_factory=GraphData, description="Knowledge graph structure"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        use_enum_values = True


# Request/Response Models for API


class CourseCreate(BaseModel):
    """Request model for creating a new course."""

    topic: str = Field(..., min_length=3, max_length=200, description="Topic to learn")
    user_id: Optional[str] = Field(None, description="User requesting the course")
    learning_path_mode: LearningPathMode = Field(
        default=LearningPathMode.FOUNDATION, description="Learning path intensity"
    )
    file_content: Optional[str] = Field(
        None, description="Optional PDF/document text content"
    )


class CourseResponse(BaseModel):
    """Response model for course operations."""

    id: str
    topic: str
    learning_path_mode: LearningPathMode
    graph_data: GraphData
    created_at: datetime
    message: Optional[str] = None

    class Config:
        use_enum_values = True


class NodeContentRequest(BaseModel):
    """Request model for generating node content."""

    accessibility_mode: str = Field(
        default="visual", description="Content format: visual, audio, simplified_text"
    )


class NodeContentResponse(BaseModel):
    """Response model for node learning content."""

    node_id: str
    heading: str
    analogy: Optional[str] = None
    core_definition: str
    summary: str
    audio_url: Optional[str] = None
    remedial_content: Optional[str] = None


class QuizAttempt(BaseModel):
    """Request model for quiz submission."""

    answer: str = Field(..., description="User's answer to the quiz question")


class QuizResult(BaseModel):
    """Response model for quiz grading."""

    passed: bool
    score: int = Field(..., ge=0, le=100)
    feedback: str
    status: str = Field(..., description="mastered, needs_repair, retry")
    remedial_content: Optional[str] = None
    unlocked_nodes: list[str] = Field(default_factory=list)
