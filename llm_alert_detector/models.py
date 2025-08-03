"""
Data models for the LLM Alert Detector system.
"""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional, List, Union

class MonitoringSystemType(str, Enum):
    """Enumeration of supported monitoring system types."""
    GRAFANA = "grafana"
    PROMETHEUS = "prometheus"
    DATADOG = "datadog"
    NEW_RELIC = "new_relic"
    DEMO = "demo"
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
        if not value:
            return cls.INFO
            
        value = str(value).lower().strip()
        for severity in cls:
            if severity.value.lower() == value:
                return severity
        return cls.INFO  # Default to INFO if no match found

@dataclass
class Metric:
    """Represents a metric data point."""
    name: str
    value: float
    timestamp: datetime
    tags: Dict[str, str] = None
    source: MonitoringSystemType = MonitoringSystemType.CUSTOM
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the metric to a dictionary."""
        return {
            "name": self.name,
            "value": self.value,
            "timestamp": self.timestamp.isoformat(),
            "tags": self.tags or {},
            "source": self.source.value
        }

@dataclass
class Alert:
    """Represents an alert from a monitoring system."""
    id: str
    name: str
    status: str
    severity: AlertSeverity
    description: str
    timestamp: datetime
    source: MonitoringSystemType
    metadata: Dict[str, Any] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the alert to a dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "status": self.status,
            "severity": self.severity.value,
            "description": self.description,
            "timestamp": self.timestamp.isoformat(),
            "source": self.source.value,
            "metadata": self.metadata or {}
        }

class SystemConfig:
    """Configuration for a monitoring system."""
    def __init__(
        self,
        system_type: Union[str, MonitoringSystemType],
        url: Optional[str] = None,
        api_key: Optional[str] = None,
        app_key: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None
    ):
        self.type = MonitoringSystemType(system_type) if isinstance(system_type, str) else system_type
        self.url = url
        self.api_key = api_key
        self.app_key = app_key
        self.username = username
        self.password = password
        self.extra = extra or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the config to a dictionary."""
        return {
            "type": self.type.value,
            "url": self.url,
            "api_key": self.api_key,
            "app_key": self.app_key,
            "username": self.username,
            "extra": self.extra
        }
