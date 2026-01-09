"""
User Models for CogniAdapt
Defines user profiles and accessibility preferences.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AccessibilityMode(str, Enum):
    """User's preferred content delivery mode."""

    VISUAL = "visual"
    AUDIO_FOCUSED = "audio_focused"
    SIMPLIFIED_TEXT = "simplified_text"


class AccessibilityFeature(str, Enum):
    """Available accessibility features."""

    DYSLEXIA_FONT = "dyslexia_font"
    HIGH_CONTRAST = "high_contrast"
    LARGER_TEXT = "larger_text"
    SCREEN_READER_OPTIMIZED = "screen_reader_optimized"


class UserPreferences(BaseModel):
    """
    User preferences for content delivery and accessibility.

    Attributes:
        mode: Primary content delivery preference
        accessibility: List of enabled accessibility features
        playback_speed: Audio playback speed multiplier
    """

    mode: AccessibilityMode = Field(
        default=AccessibilityMode.VISUAL, description="Content delivery mode"
    )
    accessibility: list[str] = Field(
        default_factory=list, description="Enabled accessibility features"
    )
    playback_speed: float = Field(
        default=1.0, ge=0.5, le=2.0, description="Audio playback speed"
    )


class User(BaseModel):
    """
    User document stored in Cosmos DB.

    Attributes:
        id: Unique user identifier
        partition_key: Partition key (same as id for users)
        email: User's email address
        display_name: User's display name
        preferences: Accessibility and content preferences
        created_at: Account creation timestamp
        updated_at: Last profile update timestamp
    """

    id: str = Field(..., description="Unique user identifier")
    partition_key: str = Field(..., description="Cosmos DB partition key")
    email: Optional[str] = Field(None, description="User email")
    display_name: Optional[str] = Field(None, description="Display name")
    hashed_password: Optional[str] = Field(None, description="Hashed password")
    preferences: UserPreferences = Field(
        default_factory=UserPreferences, description="User preferences"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        use_enum_values = True


class UserCreate(BaseModel):
    """Request model for creating a new user."""

    password: str = Field(..., description="Password")
    email: str = Field(..., description="User email")
    display_name: Optional[str] = Field(None, description="Display name")
    preferences: Optional[UserPreferences] = None


class UserUpdate(BaseModel):
    """Request model for updating user preferences."""

    display_name: Optional[str] = None
    preferences: Optional[UserPreferences] = None
