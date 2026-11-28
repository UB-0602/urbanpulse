"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """UrbanPulse configuration. All values come from .env or environment."""
    
    # Database (supports either full DATABASE_URL or individual POSTGRES_* vars)
    database_url_override: Optional[str] = Field(default=None, validation_alias="DATABASE_URL")
    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "urbanpulse"
    postgres_user: str = "urbanpulse"
    postgres_password: str = "changeme"
    
    # Redis
    redis_url: Optional[str] = Field(default=None, validation_alias="REDIS_URL")
    redis_host: str = "redis"
    redis_port: int = 6379
    
    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    
    # Data mode
    data_mode: str = Field(default="simulated", description="live, cached, or simulated")
    
    # Bounding box
    bbox_min_lat: float = 22.710
    bbox_min_lon: float = 75.845
    bbox_max_lat: float = 22.755
    bbox_max_lon: float = 75.895
    
    # Telegram
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    
    @property
    def database_url(self) -> str:
        if self.database_url_override:
            url = self.database_url_override
            if url.startswith("postgres://"):
                url = url.replace("postgres://", "postgresql://", 1)
            return url
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
    
    @property
    def bbox_tuple(self) -> tuple[float, float, float, float]:
        """Return (north, south, east, west) for OSMnx."""
        return (self.bbox_max_lat, self.bbox_min_lat, self.bbox_max_lon, self.bbox_min_lon)
    
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
