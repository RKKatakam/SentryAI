from pydantic import BaseSettings
from typing import List, Optional

class Settings(BaseSettings):
    # Grafana Configuration
    GRAFANA_URL: str = "http://localhost:3000"
    GRAFANA_API_KEY: str = ""
    
    # LLM Configuration
    LLM_MODEL: str = "gpt-4"
    OPENAI_API_KEY: str = ""
    
    # Enterprise System Configuration
    ENTERPRISE_SYSTEMS: List[str] = []
    
    # Monitoring Configuration
    MONITOR_INTERVAL: int = 60  # seconds
    ALERT_THRESHOLD: float = 0.8  # Confidence threshold for failure detection
    
    class Config:
        env_file = ".env"

settings = Settings()
