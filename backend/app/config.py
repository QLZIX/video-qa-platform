"""Application configuration"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings"""

    # Database
    database_url: str

    # Redis
    redis_url: str

    # OpenAI
    openai_api_key: str

    # YouTube
    youtube_api_key: Optional[str] = None

    # RapidAPI (YouTube Media Downloader)
    rapidapi_key: Optional[str] = None
    rapidapi_host: str = "youtube-media-downloader.p.rapidapi.com"

    # App
    environment: str = "development"
    debug: bool = True

    # CORS
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # Vector search
    vector_similarity_threshold: float = 0.7
    vector_search_limit: int = 10

    # Text chunking
    chunk_size: int = 400
    chunk_overlap: int = 50

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Ignore extra fields like DB_PASSWORD, POSTGRES_PASSWORD


settings = Settings()
