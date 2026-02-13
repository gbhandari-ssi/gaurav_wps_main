from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    """Application settings and configuration"""
    
    # Application
    APP_NAME: str = "Workplace Safety Monitor"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Database
    DATABASE_URL: str = "sqlite:///./workplace_safety.db"
    
    # Security
    SECRET_KEY: str = "q9N2rT3sFZkKxYwPpR8h2bJv0m6D7A1LxE5UoT"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    # CORS_ORIGINS: str = "http://localhost:8080,http://localhost:8000"
    CORS_ORIGINS: str = "*"
    
    # Computer Vision
    # MODEL_PATH: str = "./models/yolov8n.pt"
    MODEL_PATH: str = "./models/best.pt"
    CONFIDENCE_THRESHOLD: float = 0.5
    IOU_THRESHOLD: float = 0.4
    
    # File Upload
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE: int = 100000000
    ALLOWED_VIDEO_EXTENSIONS: str = ".mp4,.avi,.mov,.mkv"
    ALLOWED_IMAGE_EXTENSIONS: str = ".jpg,.jpeg,.png"
    
    # Risk Assessment
    HIGH_RISK_THRESHOLD: int = 75
    MEDIUM_RISK_THRESHOLD: int = 50
    LOW_RISK_THRESHOLD: int = 25

    EMP_PROFILE_UPLOAD_DIR: str = "uploads/employee/profiles"
    ALLOWED_EXTENSIONS_FOR_FACE_ENROLL: set[str] = {"jpg", "jpeg", "png"}
    
    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    @property
    def allowed_video_extensions_list(self) -> List[str]:
        return [ext.strip() for ext in self.ALLOWED_VIDEO_EXTENSIONS.split(",")]
    
    @property
    def allowed_image_extensions_list(self) -> List[str]:
        return [ext.strip() for ext in self.ALLOWED_IMAGE_EXTENSIONS.split(",")]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
