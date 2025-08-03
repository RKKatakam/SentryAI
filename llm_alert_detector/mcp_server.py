import asyncio
import logging
import json
import os
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any, Type, TypeVar, Generic, Union, Set
from pydantic import BaseModel, Field
from collections import defaultdict

# Configure logging first
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import config and LLMAnalyzer after logging is set up
from .config import Settings
from .llm_analyzer import LLMAnalyzer
from .models import Alert, Metric, MonitoringSystemType, AlertSeverity
from .grafana_client import GrafanaClient
from .prometheus_client import PrometheusClient
from .datadog_client import DatadogClient
from .correlation_engine import CorrelationEngine, CorrelationRule, CorrelationStrategy
from .historical_analyzer import HistoricalAnalyzer, TrendAnalysisResult, Anomaly, AnomalyType

class MonitoringSystem(ABC):
    """Base class for all monitoring system integrations"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.connected = False
        self.system_type: MonitoringSystemType = MonitoringSystemType.CUSTOM
    
    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to the monitoring system"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to the monitoring system"""
        pass
    
    @abstractmethod
    async def get_alerts(self, filters: Optional[Dict[str, Any]] = None) -> List[Alert]:
        """Retrieve alerts from the monitoring system"""
        pass
    
    @abstractmethod
    async def get_metrics(self, query: str, start_time: datetime, end_time: datetime) -> List[Metric]:
        """Retrieve metrics from the monitoring system"""
        pass
    
    @abstractmethod
    async def resolve_alert(self, alert_id: str, comment: str = "") -> bool:
        """Resolve/acknowledge an alert"""
        pass

class MCPServer:
    """
    Monitoring Control Plane Server that coordinates between multiple monitoring systems
    and provides a unified interface for alert management and analysis.
    """
    
    def __init__(
        self,
        settings: Optional[Settings] = None,
        llm_analyzer: Optional[LLMAnalyzer] = None,
        correlation_engine: Optional[CorrelationEngine] = None,
        historical_analyzer: Optional[HistoricalAnalyzer] = None
    ):
        """
        Initialize the MCP Server.
        
        Args:
            settings: Application settings. If not provided, will be loaded from environment.
            llm_analyzer: Optional LLMAnalyzer instance for alert analysis.
            correlation_engine: Optional CorrelationEngine instance for alert correlation.
            historical_analyzer: Optional HistoricalAnalyzer for trend and pattern analysis.
        """
        self.settings = settings or Settings()
        self.llm_analyzer = llm_analyzer
        self.correlation_engine = correlation_engine or CorrelationEngine()
        self.historical_analyzer = historical_analyzer or HistoricalAnalyzer()
        self.clients: Dict[MonitoringSystemType, Any] = {}
        self.connected = False
        self.logger = logging.getLogger(__name__)
        
        # Initialize monitoring system clients
        self._init_clients()

    def _init_clients(self):
        """Initialize monitoring system clients based on configuration"""
        if self.settings.grafana_enabled:
            self.clients[MonitoringSystemType.GRAFANA] = GrafanaClient(
                base_url=self.settings.grafana_url,
                api_key=self.settings.grafana_api_key
            )
        
        if self.settings.prometheus_enabled:
            self.clients[MonitoringSystemType.PROMETHEUS] = PrometheusClient(
                base_url=self.settings.prometheus_url,
                username=self.settings.prometheus_username,
                password=self.settings.prometheus_password
            )
        
        if self.settings.datadog_enabled:
            self.clients[MonitoringSystemType.DATADOG] = DatadogClient(
                api_key=self.settings.datadog_api_key,
                app_key=self.settings.datadog_app_key,
                site=self.settings.datadog_site
            )

    async def connect(self) -> bool:
        """
        Connect to all configured monitoring systems.
        
        Returns:
            bool: True if all required connections were successful, False otherwise
        """
        if self.connected:
            return True
            
        self.logger.info("Connecting to monitoring systems...")
        
        # Connect to each client
        connected = True
        for system_type, client in self.clients.items():
            try:
                if hasattr(client, 'connect') and callable(client.connect):
                    result = await client.connect()
                    if not result:
                        self.logger.warning(f"Failed to connect to {system_type.name}")
                        connected = False
            except Exception as e:
                self.logger.error(f"Error connecting to {system_type.name}: {str(e)}")
                connected = False
        
        self.connected = connected
        if connected:
            self.logger.info(f"MCP server connected to {len(self.clients)} monitoring systems")
        else:
            self.logger.warning("Some monitoring systems failed to connect")
            
        return connected

    async def get_all_alerts(
        self, 
        active_only: bool = True,
        system_types: Optional[List[MonitoringSystemType]] = None,
        **filters
    ) -> Dict[MonitoringSystemType, List[Alert]]:
        """
        Get all alerts from all monitoring systems.
        
        Args:
            active_only: If True, only return active/non-silenced alerts
            system_types: List of system types to query. If None, query all configured systems.
            **filters: Additional filters to apply (e.g., severity, environment)
            
        Returns:
            Dictionary mapping system types to lists of alerts
        """
        if not self.connected and not await self.connect():
            self.logger.error("Not connected to any monitoring systems")
            return {}
            
        system_types = system_types or list(self.clients.keys())
        all_alerts = {}
        
        for system_type in system_types:
            if system_type not in self.clients:
                self.logger.warning(f"No client configured for system type: {system_type}")
                continue
                
            client = self.clients[system_type]
            try:
                if hasattr(client, 'get_alerts'):
                    alerts = await client.get_alerts(active_only=active_only, **filters)
                    all_alerts[system_type] = alerts
                else:
                    self.logger.warning(f"Client for {system_type} does not support get_alerts")
            except Exception as e:
                self.logger.error(f"Error getting alerts from {system_type}: {str(e)}")
                all_alerts[system_type] = []
                
        return all_alerts

    async def correlate_and_analyze_incidents(
        self,
        time_window: timedelta = timedelta(minutes=30),
        min_alert_count: int = 2,
        **alert_filters
    ) -> List[Dict[str, Any]]:
        """
        Correlate alerts from all systems and analyze them as potential incidents.
        
        Args:
            time_window: Time window to consider for correlation
            min_alert_count: Minimum number of alerts to form an incident
            **alert_filters: Additional filters to apply when fetching alerts
            
        Returns:
            List of dictionaries containing incident information, including correlated alerts and analysis
        """
        # Get all alerts within the time window
        end_time = datetime.utcnow()
        start_time = end_time - time_window
        
        alert_filters.update({
            'start_time': start_time,
            'end_time': end_time,
            'active_only': True
        })
        
        all_alerts_dict = await self.get_all_alerts(**alert_filters)
        
        # Flatten the alerts from all systems
        all_alerts = []
        for system_type, alerts in all_alerts_dict.items():
            for alert in alerts:
                # Ensure system type is set on each alert
                if not hasattr(alert, 'system_type') or not alert.system_type:
                    alert.system_type = system_type
                all_alerts.append(alert)
        
        if not all_alerts:
            self.logger.info("No alerts found for the given filters")
            return []
        
        # Correlate alerts into potential incidents
        alert_groups = self.correlation_engine.correlate_alerts(all_alerts)
        
        # Filter out groups smaller than min_alert_count
        incident_groups = [group for group in alert_groups if len(group) >= min_alert_count]
        
        if not incident_groups:
            self.logger.info("No correlated incidents found")
            return []
        
        # Analyze each incident group
        incidents = []
        for i, alert_group in enumerate(incident_groups, 1):
            incident = {
                'id': f"incident-{i:03d}",
                'start_time': min(a.timestamp for a in alert_group),
                'end_time': max(a.timestamp for a in alert_group),
                'alerts': alert_group,
                'systems': {a.system_type for a in alert_group if hasattr(a, 'system_type')},
                'status': 'open',
                'severity': max(
                    (a.severity for a in alert_group if hasattr(a, 'severity') and a.severity is not None),
                    default=AlertSeverity.WARNING,
                    key=lambda s: s.value
                )
            }
            
            # Add LLM analysis if available
            if self.llm_analyzer:
                try:
                    analysis = await self.llm_analyzer.analyze_root_cause(alert_group)
                    incident['analysis'] = analysis
                except Exception as e:
                    self.logger.error(f"Error analyzing incident {incident['id']}: {str(e)}")
                    incident['analysis_error'] = str(e)
            
            incidents.append(incident)
        
        # Sort incidents by severity and start time (most severe and recent first)
        incidents.sort(key=lambda x: (-x['severity'].value, -x['start_time'].timestamp()))
        
        return incidents

    async def analyze_incidents(
        self,
        time_window: timedelta = timedelta(minutes=30),
        min_alert_count: int = 2,
        **alert_filters
    ) -> str:
        """
        Analyze incidents and return a formatted report.
        
        Args:
            time_window: Time window to analyze
            min_alert_count: Minimum number of alerts to form an incident
            **alert_filters: Additional filters to apply when fetching alerts
            
        Returns:
            Formatted incident analysis report
        """
        incidents = await self.correlate_and_analyze_incidents(
            time_window=time_window,
            min_alert_count=min_alert_count,
            **alert_filters
        )
        
        if not incidents:
            return "No incidents detected in the specified time window."
        
        report = [
            f"🔍 Incident Analysis Report",
            f"{'=' * 40}",
            f"Time Window: {time_window}",
            f"Total Incidents: {len(incidents)}",
            f"Total Alerts: {sum(len(i['alerts']) for i in incidents)}\n"
        ]
        
        for i, incident in enumerate(incidents, 1):
            report.extend([
                f"\n📌 Incident {i}: {incident['id']}",
                f"{'─' * 40}",
                f"Status:     {incident['status'].upper()}",
                f"Severity:   {incident['severity'].name}",
                f"Start Time: {incident['start_time'].isoformat()}",
                f"End Time:   {incident['end_time'].isoformat()}",
                f"Duration:   {incident['end_time'] - incident['start_time']}",
                f"Alerts:     {len(incident['alerts'])} (from {', '.join(s.name for s in incident['systems'])})",
                ""
            ])
            
            # Add alert summary
            alert_summary = defaultdict(int)
            for alert in incident['alerts']:
                alert_summary[alert.name] += 1
            
            report.append("Alerts Summary:")
            for name, count in sorted(alert_summary.items()):
                report.append(f"  • {name}: {count} alert{'s' if count > 1 else ''}")
            
            # Add analysis if available
            if 'analysis' in incident:
                analysis = incident['analysis']
                report.extend([
                    "\n📋 Analysis:",
                    f"Summary:     {analysis.get('summary', 'No summary available')}",
                    f"Root Cause:  {analysis.get('root_cause', 'Unknown')}",
                    "\n🔍 Supporting Evidence:",
                ])
                
                for evidence in analysis.get('evidence', []):
                    report.append(f"  • {evidence}")
                
                report.extend([
                    "\n🚀 Recommended Actions:",
                ])
                
                for action in analysis.get('actions', []):
                    report.append(f"  • {action}")
                
                if 'long_term_remediation' in analysis:
                    report.extend([
                        "\n🛠️  Long-term Remediation:",
                        f"  • {analysis['long_term_remediation']}"
                    ])
            
            report.append("\n" + "─" * 40)
        
        return "\n".join(report)

    async def process_alert(self, alert: Alert) -> Dict[str, Any]:
        """
        Process a new alert, including historical analysis.
        
        Args:
            alert: The alert to process
            
        Returns:
            Dictionary with processing results including historical context
        """
        result = {
            'alert_id': alert.id,
            'alert_name': alert.name,
            'timestamp': datetime.utcnow().isoformat(),
            'analysis': {}
        }
        
        # Add alert to historical analyzer
        self.historical_analyzer.add_alert(alert)
        
        # If alert has associated metrics, analyze them for trends and anomalies
        if hasattr(alert, 'metrics') and alert.metrics:
            for metric_name, metric in alert.metrics.items():
                self.historical_analyzer.add_metric_data(
                    metric_name=metric_name,
                    timestamp=alert.timestamp,
                    value=metric.value
                )
                
                # Check for trends
                trend = self.historical_analyzer.detect_trends(metric_name)
                if trend:
                    if 'trends' not in result['analysis']:
                        result['analysis']['trends'] = {}
                    result['analysis']['trends'][metric_name] = {
                        'direction': trend.direction.value,
                        'strength': trend.strength,
                        'confidence': trend.confidence,
                        'slope': trend.slope,
                        'start_value': trend.start_value,
                        'end_value': trend.end_value,
                        'start_time': trend.start_time.isoformat(),
                        'end_time': trend.end_time.isoformat()
                    }
                
                # Check for anomalies
                anomalies = self.historical_analyzer.detect_anomalies(metric_name)
                if anomalies:
                    if 'anomalies' not in result['analysis']:
                        result['analysis']['anomalies'] = {}
                    
                    result['analysis']['anomalies'][metric_name] = [
                        {
                            'timestamp': a.timestamp.isoformat(),
                            'value': a.value,
                            'expected_value': a.expected_value,
                            'deviation': a.deviation,
                            'type': a.anomaly_type.value,
                            'confidence': a.confidence,
                            'metadata': a.metadata
                        }
                        for a in anomalies
                    ]
        
        # If we have an LLM analyzer, use it to provide context
        if self.llm_analyzer:
            try:
                # Add historical context to the alert for LLM analysis
                historical_context = self._get_historical_context(alert)
                enhanced_alert = alert.copy()
                enhanced_alert.metadata = enhanced_alert.metadata or {}
                enhanced_alert.metadata['historical_context'] = historical_context
                
                # Perform analysis with historical context
                analysis = await self.llm_analyzer.analyze_alert(enhanced_alert)
                result['analysis']['llm'] = analysis
                
            except Exception as e:
                self.logger.error(f"Error in LLM analysis: {str(e)}", exc_info=True)
                result['analysis']['llm_error'] = str(e)
        
        return result
    
    def _get_historical_context(self, alert: Alert) -> Dict[str, Any]:
        """
        Get historical context for an alert.
        
        Args:
            alert: The alert to get context for
            
        Returns:
            Dictionary with historical context
        """
        context = {
            'similar_past_alerts': [],
            'metric_trends': {},
            'alert_patterns': []
        }
        
        # Get similar past alerts
        if hasattr(alert, 'name'):
            # Look for alerts with similar names in the past
            past_alerts = [
                a for a in self.historical_analyzer.alert_history
                if a.name == alert.name and a.id != alert.id
            ]
            
            context['similar_past_alerts'] = [
                {
                    'id': a.id,
                    'timestamp': a.timestamp.isoformat(),
                    'severity': a.severity.value if hasattr(a, 'severity') else 'unknown',
                    'status': a.status.value if hasattr(a, 'status') else 'unknown'
                }
                for a in past_alerts[-10:]  # Limit to last 10 similar alerts
            ]
        
        # Get metric trends if available
        if hasattr(alert, 'metrics') and alert.metrics:
            for metric_name in alert.metrics.keys():
                # Check for trends
                trend = self.historical_analyzer.detect_trends(metric_name)
                if trend:
                    context['metric_trends'][metric_name] = {
                        'direction': trend.direction.value,
                        'strength': trend.strength,
                        'confidence': trend.confidence,
                        'slope': trend.slope
                    }
                
                # Check for seasonality
                seasonality = self.historical_analyzer.analyze_seasonality(metric_name)
                if seasonality.get('has_seasonality', False):
                    if 'seasonality' not in context:
                        context['seasonality'] = {}
                    context['seasonality'][metric_name] = seasonality
        
        # Detect alert patterns
        patterns = self.historical_analyzer.detect_alert_patterns()
        context['alert_patterns'] = [
            {
                'alert_name': p['alert_name'],
                'occurrences': p['occurrences'],
                'avg_interval_seconds': p['avg_interval_seconds'],
                'regularity': p['regularity'],
                'confidence': p['confidence']
            }
            for p in patterns
            if p['alert_name'] == alert.name or p['alert_name'] in alert.name
        ]
        
        return context
    
    async def analyze_historical_metrics(
        self,
        metric_names: List[str],
        start_time: datetime,
        end_time: Optional[datetime] = None,
        analysis_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Perform historical analysis on metrics.
        
        Args:
            metric_names: List of metric names to analyze
            start_time: Start time for analysis
            end_time: End time for analysis (defaults to now)
            analysis_types: Types of analysis to perform (trend, anomaly, seasonality)
            
        Returns:
            Dictionary with analysis results
        """
        end_time = end_time or datetime.utcnow()
        analysis_types = analysis_types or ['trend', 'anomaly', 'seasonality']
        
        results = {}
        
        for metric_name in metric_names:
            metric_results = {}
            
            # Get historical data
            data = self.historical_analyzer.get_metric_history(
                metric_name, 
                start_time=start_time,
                end_time=end_time
            )
            
            if not data:
                results[metric_name] = {'error': 'No data available'}
                continue
            
            # Perform requested analyses
            if 'trend' in analysis_types:
                trend = self.historical_analyzer.detect_trends(metric_name)
                if trend:
                    metric_results['trend'] = {
                        'direction': trend.direction.value,
                        'strength': trend.strength,
                        'confidence': trend.confidence,
                        'slope': trend.slope,
                        'start_value': trend.start_value,
                        'end_value': trend.end_value,
                        'start_time': trend.start_time.isoformat(),
                        'end_time': trend.end_time.isoformat()
                    }
            
            if 'anomaly' in analysis_types:
                anomalies = self.historical_analyzer.detect_anomalies(metric_name)
                if anomalies:
                    metric_results['anomalies'] = [
                        {
                            'timestamp': a.timestamp.isoformat(),
                            'value': a.value,
                            'expected_value': a.expected_value,
                            'deviation': a.deviation,
                            'type': a.anomaly_type.value,
                            'confidence': a.confidence
                        }
                        for a in anomalies
                    ]
            
            if 'seasonality' in analysis_types:
                seasonality = self.historical_analyzer.analyze_seasonality(metric_name)
                metric_results['seasonality'] = seasonality
            
            results[metric_name] = metric_results
        
        return results
    
    async def generate_historical_report(
        self,
        metric_names: List[str],
        start_time: datetime,
        end_time: Optional[datetime] = None,
        analysis_types: Optional[List[str]] = None
    ) -> str:
        """
        Generate a human-readable historical analysis report.
        
        Args:
            metric_names: List of metric names to include in the report
            start_time: Start time for analysis
            end_time: End time for analysis (defaults to now)
            analysis_types: Types of analysis to include
            
        Returns:
            Formatted report as a string
        """
        end_time = end_time or datetime.utcnow()
        analysis = await self.analyze_historical_metrics(
            metric_names, start_time, end_time, analysis_types
        )
        
        report = [
            f"Historical Analysis Report",
            f"{'=' * 40}",
            f"Time Range: {start_time.isoformat()} to {end_time.isoformat()}",
            f"Metrics Analyzed: {', '.join(metric_names)}",
            ""
        ]
        
        for metric_name, results in analysis.items():
            report.append(f"\nMetric: {metric_name}")
            report.append(f"{'─' * (len(metric_name) + 9)}")
            
            if 'error' in results:
                report.append(f"  Error: {results['error']}")
                continue
            
            if 'trend' in results:
                trend = results['trend']
                report.extend([
                    "  Trend Analysis:",
                    f"  • Direction: {trend['direction'].capitalize()}",
                    f"  • Strength: {trend['strength']:.2f} (confidence: {trend['confidence']:.2f})",
                    f"  • Slope: {trend['slope']:.4f} units/second",
                    f"  • Value Change: {trend['start_value']:.2f} → {trend['end_value']:.2f}",
                    f"  • Time Range: {trend['start_time']} to {trend['end_time']}"
                ])
            
            if 'anomalies' in results and results['anomalies']:
                report.append("\n  Detected Anomalies:")
                for i, anomaly in enumerate(results['anomalies'][:5], 1):  # Limit to top 5
                    report.extend([
                        f"  {i}. {anomaly['timestamp']} - {anomaly['type'].capitalize()}",
                        f"     Value: {anomaly['value']:.2f} (expected ~{anomaly['expected_value']:.2f})",
                        f"     Deviation: {anomaly['deviation']:.2f}σ (confidence: {anomaly['confidence']:.2f})"
                    ])
                if len(results['anomalies']) > 5:
                    report.append(f"  ... and {len(results['anomalies']) - 5} more anomalies")
            
            if 'seasonality' in results and results['seasonality'].get('has_seasonality', False):
                s = results['seasonality']
                report.extend([
                    "\n  Seasonality Analysis:",
                    f"  • Detected: Yes (period: {s['period']} {s['period_units']})",
                    f"  • Strength: {s['strength']:.2f} (confidence: {s['confidence']:.2f})",
                    f"  • Stationary: {'Yes' if s['is_stationary'] else 'No'}",
                    f"  • ADF p-value: {s['adf_p_value']:.4f}"
                ])
            
            report.append("")  # Add spacing between metrics
        
        return "\n".join(report)

# Example usage
async def main():
    # Example configuration
    config = {
        "monitoring_systems": [
            {
                "type": "grafana",
                "url": "http://localhost:3000",
                "api_key": "your_grafana_api_key"
            },
            {
                "type": "prometheus",
                "url": "http://localhost:9090"
            },
            {
                "type": "datadog",
                "api_key": "your_datadog_api_key",
                "app_key": "your_datadog_app_key"
            }
        ]
    }
    
    # Create and start the MCP server
    server = MCPServer()
    
    try:
        # Connect to all configured systems
        connected = await server.connect()
        if not connected:
            logger.error("Failed to connect to one or more monitoring systems")
            return
        
        # Get and analyze alerts
        analysis = await server.analyze_incidents()
        print(analysis)
        
    except Exception as e:
        logger.error(f"Error in MCP server: {str(e)}")
    finally:
        # Clean up
        await server.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
