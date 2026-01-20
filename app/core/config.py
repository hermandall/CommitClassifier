from pydantic_settings import BaseSettings
from typing import List, Optional
import os

class Settings(BaseSettings):
    PROJECT_NAME: str = "CommitClassifier"
    API_V1_STR: str = "/api/v1"
    
    MODEL_ID: str = "meta-llama/Llama-3.2-1B-Instruct"
    DEVICE_MAP: str = "auto"
    TORCH_DTYPE: str = "float16" 
    MAX_INPUT_TOKENS: int = 1800
    CAT_MAX_NEW_TOKENS: int = 64
    
    BATCH_SIZE: int = 1
    USE_HEURISTICS: bool = True
    RECLASSIFY_ALL: bool = False
    
    BASE_STORAGE_PATH: str = "./storage"
    REPOS_PATH: str = f"{BASE_STORAGE_PATH}/repos"
    PLOT_OUTPUT_DIR: str = f"{BASE_STORAGE_PATH}/plots"
    DATABASE_URL: str = "sqlite:///./sql_app.db"

    class Config:
        case_sensitive = True

settings = Settings()
