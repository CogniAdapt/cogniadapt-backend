"""
CogniAdapt Configuration Module
Manages environment variables and application settings using Pydantic BaseSettings.
"""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    Uses .env file for local development.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application Settings
    app_name: str = "CogniAdapt"
    app_version: str = "1.0.0"
    debug: bool = False

    # MongoDB Settings
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_database: str = "cogniadapt"

    # Groq Settings
    groq_api_key: Optional[str] = None
    groq_model: str = "llama3-70b-8192"

    # Azure Cosmos DB Settings
    azure_cosmos_endpoint: Optional[str] = None
    azure_cosmos_key: Optional[str] = None
    azure_cosmos_database: str = "cogniadapt"

    # Container names
    cosmos_courses_container: str = "courses"
    cosmos_users_container: str = "users"
    cosmos_progress_container: str = "progress"

    # Azure OpenAI Settings (Deprecated/Optional)
    azure_openai_api_key: Optional[str] = None
    azure_openai_endpoint: Optional[str] = None
    azure_openai_api_version: str = "2024-02-15-preview"
    azure_openai_deployment_name: str = "gpt-4o"

    # Azure Speech Settings (Optional)
    azure_speech_key: Optional[str] = None
    azure_speech_region: Optional[str] = None

    # Azure Blob Storage Settings (Optional)
    azure_storage_connection_string: Optional[str] = None
    azure_storage_container: str = "audio-files"

    # CORS Settings
    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    """
    Returns cached settings instance.
    Uses lru_cache to ensure settings are loaded only once.
    """
    return Settings()
