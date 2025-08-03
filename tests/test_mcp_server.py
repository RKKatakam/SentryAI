import pytest
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock, AsyncMock
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from llm_alert_detector.mcp_server import MCPServer, MonitoringSystem, Alert, Metric
from llm_alert_detector.config import MonitoringSystemType

# Import the system classes for type hints
from llm_alert_detector.systems.grafana_system import GrafanaSystem
from llm_alert_detector.systems.prometheus_system import PrometheusSystem
from llm_alert_detector.systems.datadog_system import DatadogSystem

# Test configuration
TEST_CONFIG = {
    "monitoring_systems": [
        {
            "type": "grafana",
            "url": "http://localhost:3000",
            "api_key": "test_grafana_key"
        },
        {
            "type": "prometheus",
            "url": "http://localhost:9090"
        },
        {
            "type": "datadog",
            "api_key": "test_datadog_key",
            "app_key": "test_datadog_app_key"
        }
    ]
}

# Mock the settings to use our test config
@pytest.fixture(autouse=True)
def mock_settings(monkeypatch):
    from llm_alert_detector.config import settings, MonitoringSystemType, SystemConfig
    
    # Create test configs
    grafana_config = SystemConfig(
        type=MonitoringSystemType.GRAFANA,
        url="http://localhost:3000",
        api_key="test_grafana_key"
    )
    
    prometheus_config = SystemConfig(
        type=MonitoringSystemType.PROMETHEUS,
        url="http://localhost:9090"
    )
    
    datadog_config = SystemConfig(
        type=MonitoringSystemType.DATADOG,
        api_key="test_datadog_key",
        app_key="test_datadog_app_key"
    )
    
    # Override the settings
    monkeypatch.setattr(settings, 'monitoring_systems', [
        grafana_config,
        prometheus_config,
        datadog_config
    ])
    
    return settings

# Fixtures
@pytest.fixture
def mock_grafana_system():
    with patch('llm_alert_detector.systems.grafana_system.GrafanaSystem') as mock_cls:
        # Create a mock instance with async methods
        mock_instance = AsyncMock()
        # Configure the mock instance
        mock_instance.system_type = MonitoringSystemType.GRAFANA
        mock_instance.connected = True
        
        # Configure get_alerts to return a list of alerts
        mock_instance.get_alerts.return_value = [
            Alert(
                id="alert1",
                name="High CPU",
                status="firing",
                severity="high",
                description="CPU usage is above 90%",
                timestamp=datetime.now(timezone.utc),
                source=MonitoringSystemType.GRAFANA
            )
        ]
        
        # Configure get_metrics to return a list of metrics
        mock_instance.get_metrics.return_value = [
            Metric(
                name="cpu_usage",
                value=95.5,
                timestamp=datetime.now(timezone.utc),
                tags={"host": "server1"},
                source=MonitoringSystemType.GRAFANA
            )
        ]
        
        # Configure resolve_alert to return True
        mock_instance.resolve_alert.return_value = True
        # Make connect return the mock instance
        mock_cls.return_value = mock_instance
        yield mock_cls

@pytest.fixture
def mock_prometheus_system():
    with patch('llm_alert_detector.systems.prometheus_system.PrometheusSystem') as mock_cls:
        # Create a mock instance with async methods
        mock_instance = AsyncMock()
        # Configure the mock instance
        mock_instance.system_type = MonitoringSystemType.PROMETHEUS
        mock_instance.connected = True
        
        # Configure get_alerts to return a list of alerts
        mock_instance.get_alerts.return_value = [
            Alert(
                id="alert2",
                name="High Memory",
                status="firing",
                severity="critical",
                description="Memory usage is above 95%",
                timestamp=datetime.now(timezone.utc),
                source=MonitoringSystemType.PROMETHEUS
            )
        ]
        
        # Configure get_metrics to return a list of metrics
        mock_instance.get_metrics.return_value = [
            Metric(
                name="memory_usage",
                value=97.2,
                timestamp=datetime.now(timezone.utc),
                tags={"host": "server2"},
                source=MonitoringSystemType.PROMETHEUS
            )
        ]
        
        # Configure resolve_alert to return True
        mock_instance.resolve_alert.return_value = True
        # Make connect return the mock instance
        mock_cls.return_value = mock_instance
        yield mock_cls

@pytest.fixture
def mock_datadog_system():
    with patch('llm_alert_detector.systems.datadog_system.DatadogSystem') as mock_cls:
        # Create a mock instance with async methods
        mock_instance = AsyncMock()
        # Configure the mock instance
        mock_instance.system_type = MonitoringSystemType.DATADOG
        mock_instance.connected = True
        
        # Configure get_alerts to return a list of alerts
        mock_instance.get_alerts.return_value = [
            Alert(
                id="alert3",
                name="High Disk",
                status="warning",
                severity="medium",
                description="Disk usage is above 85%",
                timestamp=datetime.now(timezone.utc),
                source=MonitoringSystemType.DATADOG
            )
        ]
        
        # Configure get_metrics to return a list of metrics
        mock_instance.get_metrics.return_value = [
            Metric(
                name="disk_usage",
                value=86.7,
                timestamp=datetime.now(timezone.utc),
                tags={"device": "/dev/sda1"},
                source=MonitoringSystemType.DATADOG
            )
        ]
        
        # Configure resolve_alert to return True
        mock_instance.resolve_alert.return_value = True
        # Make connect return the mock instance
        mock_cls.return_value = mock_instance
        yield mock_cls

@pytest.fixture
@pytest.mark.asyncio
async def mcp_server(mock_grafana_system, mock_prometheus_system, mock_datadog_system):
    server = MCPServer(TEST_CONFIG)
    await server.connect()
    yield server
    await server.disconnect()

# Tests
@pytest.mark.asyncio
async def test_connect(mcp_server):
    """Test that the MCP server can connect to all configured systems"""
    assert mcp_server.connected
    assert len(mcp_server.systems) == 3
    assert MonitoringSystemType.GRAFANA in mcp_server.systems
    assert MonitoringSystemType.PROMETHEUS in mcp_server.systems
    assert MonitoringSystemType.DATADOG in mcp_server.systems

@pytest.mark.asyncio
async def test_get_all_alerts(mcp_server):
    """Test retrieving alerts from all systems"""
    alerts_by_system = await mcp_server.get_all_alerts()
    
    # Check that we got alerts from all systems
    assert len(alerts_by_system) == 3
    assert len(alerts_by_system[MonitoringSystemType.GRAFANA]) == 1
    assert len(alerts_by_system[MonitoringSystemType.PROMETHEUS]) == 1
    assert len(alerts_by_system[MonitoringSystemType.DATADOG]) == 1
    
    # Check alert content
    grafana_alert = alerts_by_system[MonitoringSystemType.GRAFANA][0]
    assert grafana_alert.name == "High CPU"
    assert grafana_alert.status == "firing"

@pytest.mark.asyncio
async def test_analyze_alerts(mock_grafana_system, mock_prometheus_system, mock_datadog_system):
    """Test analyzing alerts across all systems"""
    # Create test alerts for each system
    test_alert_grafana = Alert(
        id="alert1",
        name="High CPU",
        status="firing",
        severity="high",
        description="CPU usage is above 90%",
        timestamp=datetime.now(timezone.utc),
        source=MonitoringSystemType.GRAFANA
    )
    
    test_alert_prometheus = Alert(
        id="alert2",
        name="High Memory",
        status="firing",
        severity="critical",
        description="Memory usage is above 95%",
        timestamp=datetime.now(timezone.utc),
        source=MonitoringSystemType.PROMETHEUS
    )
    
    # Create a mock LLM analyzer
    mock_llm = AsyncMock()
    mock_llm.analyze_alerts.return_value = "Mocked analysis result"
    
    # Create the server with our mock LLM analyzer
    server = MCPServer(TEST_CONFIG, llm_analyzer=mock_llm)
    await server.connect()
    
    # Mock get_all_alerts
    with patch.object(server, 'get_all_alerts') as mock_get_alerts:
        # Setup mock return values
        mock_get_alerts.return_value = {
            MonitoringSystemType.GRAFANA: [test_alert_grafana],
            MonitoringSystemType.PROMETHEUS: [test_alert_prometheus],
            MonitoringSystemType.DATADOG: []  # No alerts from Datadog for this test
        }
        
        # Call the method under test
        analysis = await server.analyze_alerts()

    # Check that we got the expected structure
    assert "status" in analysis
    assert analysis["status"] == "success"
    assert "alert_count" in analysis
    assert analysis["alert_count"] == 2  # Only 2 alerts (Grafana and Prometheus)
    assert "analysis" in analysis
    assert analysis["analysis"] == "Mocked analysis result"
    assert "timestamp" in analysis

@pytest.mark.asyncio
async def test_analyze_alerts_with_llm(mock_grafana_system, mock_prometheus_system, mock_datadog_system):
    """Test analyzing alerts with LLM"""
    with patch('llm_alert_detector.mcp_server.LLMAnalyzer') as mock_llm_class:
        # Create a mock LLM analyzer
        mock_llm = AsyncMock()
        mock_llm.analyze_alerts.return_value = "Root cause analysis result"
        mock_llm_class.return_value = mock_llm
        
        # Create server and set up the mock LLM analyzer
        server = MCPServer(TEST_CONFIG)
        server.llm_analyzer = mock_llm
        await server.connect()
        
        # Mock the get_all_alerts method
        with patch.object(server, 'get_all_alerts') as mock_get_alerts:
            # Set up test alerts
            test_alert = Alert(
                id="alert1",
                name="Test Alert",
                status="firing",
                severity="high",
                description="Test alert description",
                timestamp=datetime.now(timezone.utc),
                source=MonitoringSystemType.GRAFANA
            )
            mock_get_alerts.return_value = {
                MonitoringSystemType.GRAFANA: [test_alert]
            }
            
            # Call the method under test
            analysis = await server.analyze_alerts()
            
            # Assertions
            assert "status" in analysis
            assert analysis["status"] == "success"
            assert "alert_count" in analysis
            assert analysis["alert_count"] > 0
            assert "analysis" in analysis
            assert analysis["analysis"] == "Root cause analysis result"
            assert "timestamp" in analysis
            mock_llm.analyze_alerts.assert_awaited_once()
            # Check that analyze_alerts was called with a list of alert dicts
            args, _ = mock_llm.analyze_alerts.await_args
            assert len(args) == 1
            assert isinstance(args[0], list)
            assert len(args[0]) == 1
            assert args[0][0]["id"] == "alert1"

@pytest.mark.asyncio
async def test_resolve_alert(mcp_server, mock_grafana_system):
    """Test resolving an alert"""
    alert_id = "test_alert_123"
    result = await mcp_server.resolve_alert(
        MonitoringSystemType.GRAFANA,
        alert_id,
        "Resolved by test"
    )
    
    # Check that the resolve method was called with the correct parameters
    mock_grafana_system.return_value.resolve_alert.assert_called_once_with(alert_id, "Resolved by test")
    assert result is True

@pytest.mark.asyncio
async def test_disconnect(mcp_server):
    """Test disconnecting from all systems"""
    await mcp_server.disconnect()
    assert not mcp_server.connected
    assert len(mcp_server.systems) == 0
