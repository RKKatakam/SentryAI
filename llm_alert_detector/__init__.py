"""LLM Alert Detector - A system for detecting and analyzing alerts using LLMs."""

from .models import (
    Alert,
    AlertSeverity,
    Metric,
    MonitoringSystemType,
    SystemConfig
)
from .mcp_server import MCPServer
from .llm_analyzer import LLMAnalyzer
from .config import Settings
from .historical_analyzer import HistoricalAnalyzer
from .correlation_engine import CorrelationEngine, CorrelationRule

__version__ = "0.1.0"

__all__ = [
    'MCPServer',
    'LLMAnalyzer',
    'HistoricalAnalyzer',
    'CorrelationEngine',
    'CorrelationRule',
    'Settings',
    'Alert',
    'AlertSeverity',
    'Metric',
    'MonitoringSystemType',
    'SystemConfig'
]
