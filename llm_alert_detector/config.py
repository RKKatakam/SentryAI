from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Dict, Any, List, Optional
from enum import Enum, auto

class MonitoringSystemType(str, Enum):
    GRAFANA = "grafana"
    PROMETHEUS = "prometheus"
    DATADOG = "datadog"
    NEW_RELIC = "new_relic"
    CUSTOM = "custom"

class AlertSeverity(str, Enum):
    """Standardized alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    
    @classmethod
    def from_string(cls, value: str):
        """Convert string to AlertSeverity enum, case-insensitive."""
        value = value.lower()
        for severity in cls:
            if severity.value.lower() == value:
                return severity
        return cls.INFO  # Default to INFO if no match found

class SystemConfig(BaseSettings):
    type: MonitoringSystemType
    url: Optional[str] = None
    api_key: Optional[str] = None
    app_key: Optional[str] = None  # For Datadog
    username: Optional[str] = None
    password: Optional[str] = None
    extra: Dict[str, Any] = {}

class LLMProviderType(str, Enum):
    """Supported LLM providers"""
    OPENAI = "openai"
    CLAUDE = "claude"
    # Add other providers as needed

class Settings(BaseSettings):
    # Monitoring systems configuration
    monitoring_systems: List[SystemConfig] = []
    
    # LLM Configuration
    llm_provider: LLMProviderType = LLMProviderType.OPENAI  # Default provider
    llm_model: str = "gpt-3.5-turbo"  # Default model
    llm_temperature: float = 0.7  # Default temperature
    llm_max_tokens: int = 2000  # Default max tokens
    
    # Provider-specific API keys
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None  # For Claude
    
    # General settings
    log_level: str = "INFO"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_prefix="LLM_ALERT_",
        case_sensitive=False
    )

# Create a singleton instance of settings
settings = Settings()
