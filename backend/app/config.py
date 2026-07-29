import os
from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    # App General Settings
    PROJECT_NAME: str = "NeuroBrain AI"
    API_V1_STR: str = "/api"

    # Database Settings
    DATABASE_URL: str = "postgresql://postgres:password@localhost:5432/neurobrain"

    # Redis Broker URL
    REDIS_URL: str = "redis://localhost:6379/0"

    GEMINI_API_KEY: str = ""
    GEMINI_BACKUP_KEYS: str = ""

    # Storage Paths
    UPLOAD_DIR: str = "/app/media/uploads"
    HEATMAP_DIR: str = "/app/media/heatmaps"
    MAX_UPLOAD_SIZE_MB: int = 20
    CORS_ORIGINS: list = ["*"]

    class Config:
        case_sensitive = True
        env_file = ".env"
        extra = "ignore"

settings = Settings()

# Resolve paths to absolute paths to prevent CWD dependency issues (Issue 20)
settings.UPLOAD_DIR = os.path.abspath(settings.UPLOAD_DIR)
settings.HEATMAP_DIR = os.path.abspath(settings.HEATMAP_DIR)

# Ensure physical directories exist locally/inside container
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
Path(settings.HEATMAP_DIR).mkdir(parents=True, exist_ok=True)
