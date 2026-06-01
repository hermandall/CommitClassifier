from pydantic_settings import BaseSettings
from typing import List, Optional
import os

class Settings(BaseSettings):
    PROJECT_NAME: str = "CommitClassifier"
    API_V1_STR: str = "/api/v1"
    
    # Model settings
    MODEL_ID: str = "Qwen/Qwen2.5-1.5B-Instruct"
    DEVICE_MAP: str = "auto"
    TORCH_DTYPE: str = "float16" 
    MAX_INPUT_TOKENS: int = 1800
    CAT_MAX_NEW_TOKENS: int = 64
    
    # Defaults
    BATCH_SIZE: int = 1
    COMMIT_LIMIT: int = 100
    USE_HEURISTICS: bool = True
    HEURISTIC_CONFIDENCE_THRESHOLD: float = 0.85
    RECLASSIFY_ALL: bool = False
    
    # Storage
    BASE_STORAGE_PATH: str = "./storage"
    REPOS_PATH: str = f"{BASE_STORAGE_PATH}/repos"
    PLOT_OUTPUT_DIR: str = f"{BASE_STORAGE_PATH}/plots"
    DATABASE_URL: str = "sqlite:///./sql_app.db"

    class Config:
        case_sensitive = True

settings = Settings()
