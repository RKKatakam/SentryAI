"""
Root Cause Analysis Demo

This script demonstrates LLM-driven root cause analysis across multiple components
(Redis, MySQL, BigQuery, and application servers) using mock data and playbooks.
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import random
import numpy as np
from pydantic import BaseModel, Field
from enum import Enum
import matplotlib.pyplot as plt
import os

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Mock data models
class ComponentType(str, Enum):
    REDIS = "redis"
    MYSQL = "mysql"
    BIGQUERY = "bigquery"
    APP_SERVER = "app_server"
    LOAD_BALANCER = "load_balancer"

class IssueType(str, Enum):
    CPU = "high_cpu"
    MEMORY = "high_memory"
    LATENCY = "high_latency"
    ERROR_RATE = "high_error_rate"
    CONNECTION = "connection_issue"
    TIMEOUT = "timeout"

class Alert(BaseModel):
    id: str
    name: str
    component: ComponentType
    issue_type: IssueType
    severity: str
    timestamp: datetime
    details: Dict[str, Any] = Field(default_factory=dict)
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "component": self.component.value,
            "issue_type": self.issue_type.value,
            "severity": self.severity,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details
        }

class Metric(BaseModel):
    name: str
    component: ComponentType
    timestamps: List[datetime]
    values: List[float]
    
    def to_dict(self):
        return {
            "name": self.name,
            "component": self.component.value,
            "timestamps": [ts.isoformat() for ts in self.timestamps],
            "values": self.values
        }

class MockDataGenerator:
    """Generates realistic mock data for root cause analysis."""
    
    def __init__(self, seed: int = 42):
        self.rng = np.random.RandomState(seed)
        self.components = [
            (ComponentType.APP_SERVER, f"app-{i}") for i in range(3)
        ] + [
            (ComponentType.REDIS, "redis-master"),
            (ComponentType.MYSQL, "mysql-primary"),
            (ComponentType.BIGQUERY, "bigquery-1"),
            (ComponentType.LOAD_BALANCER, "haproxy-1")
        ]
    
    def generate_metrics(self, start_time: datetime, end_time: datetime) -> List[Metric]:
        """Generate metrics for all components."""
        delta = end_time - start_time
        num_points = int(delta.total_seconds() / 60)  # 1-minute intervals
        timestamps = [start_time + timedelta(minutes=i) for i in range(num_points)]
        
        metrics = []
        
        for component, name in self.components:
            if component == ComponentType.APP_SERVER:
                metrics.extend(self._generate_app_server_metrics(name, timestamps))
            elif component == ComponentType.REDIS:
                metrics.extend(self._generate_redis_metrics(name, timestamps))
            elif component == ComponentType.MYSQL:
                metrics.extend(self._generate_mysql_metrics(name, timestamps))
            elif component == ComponentType.BIGQUERY:
                metrics.extend(self._generate_bigquery_metrics(name, timestamps))
            elif component == ComponentType.LOAD_BALANCER:
                metrics.extend(self._generate_lb_metrics(name, timestamps))
        
        return metrics
    
    def _generate_app_server_metrics(self, name: str, timestamps: List[datetime]) -> List[Metric]:
        """Generate metrics for an application server."""
        base_cpu = 20 + 10 * np.sin(np.linspace(0, 10, len(timestamps)))
        cpu_usage = base_cpu + self.rng.normal(0, 5, len(timestamps))
        
        base_mem = 40 + 5 * np.sin(np.linspace(0, 8, len(timestamps)))
        mem_usage = base_mem + self.rng.normal(0, 3, len(timestamps))
        
        return [
            Metric(
                name="cpu_usage",
                component=ComponentType.APP_SERVER,
                timestamps=timestamps,
                values=cpu_usage.tolist()
            ),
            Metric(
                name="memory_usage",
                component=ComponentType.APP_SERVER,
                timestamps=timestamps,
                values=mem_usage.tolist()
            ),
            Metric(
                name="request_latency",
                component=ComponentType.APP_SERVER,
                timestamps=timestamps,
                values=(100 + 20 * np.sin(np.linspace(0, 12, len(timestamps))) + self.rng.normal(0, 10, len(timestamps))).tolist()
            ),
            Metric(
                name="error_rate",
                component=ComponentType.APP_SERVER,
                timestamps=timestamps,
                values=(0.5 + 0.3 * np.sin(np.linspace(0, 15, len(timestamps))) + self.rng.normal(0, 0.2, len(timestamps))).clip(0, 5).tolist()
            )
        ]
    
    def _generate_redis_metrics(self, name: str, timestamps: List[datetime]) -> List[Metric]:
        """Generate metrics for Redis."""
        return [
            Metric(
                name="cache_hit_rate",
                component=ComponentType.REDIS,
                timestamps=timestamps,
                values=(80 + 10 * np.sin(np.linspace(0, 8, len(timestamps))) + self.rng.normal(0, 3, len(timestamps))).clip(60, 100).tolist()
            ),
            Metric(
                name="memory_used",
                component=ComponentType.REDIS,
                timestamps=timestamps,
                values=(50 + 20 * np.sin(np.linspace(0, 5, len(timestamps))) + self.rng.normal(0, 5, len(timestamps))).clip(10, 90).tolist()
            )
        ]
    
    def _generate_mysql_metrics(self, name: str, timestamps: List[datetime]) -> List[Metric]:
        """Generate metrics for MySQL."""
        return [
            Metric(
                name="query_latency",
                component=ComponentType.MYSQL,
                timestamps=timestamps,
                values=(50 + 20 * np.sin(np.linspace(0, 10, len(timestamps))) + self.rng.normal(0, 10, len(timestamps))).clip(10, 500).tolist()
            ),
            Metric(
                name="active_connections",
                component=ComponentType.MYSQL,
                timestamps=timestamps,
                values=(20 + 5 * np.sin(np.linspace(0, 8, len(timestamps))) + self.rng.poisson(3, len(timestamps))).clip(5, 50).tolist()
            )
        ]
    
    def _generate_bigquery_metrics(self, name: str, timestamps: List[datetime]) -> List[Metric]:
        """Generate metrics for BigQuery."""
        return [
            Metric(
                name="query_execution_time",
                component=ComponentType.BIGQUERY,
                timestamps=timestamps,
                values=(200 + 50 * np.sin(np.linspace(0, 6, len(timestamps))) + self.rng.normal(0, 30, len(timestamps))).clip(50, 2000).tolist()
            ),
            Metric(
                name="slots_used",
                component=ComponentType.BIGQUERY,
                timestamps=timestamps,
                values=(60 + 20 * np.sin(np.linspace(0, 7, len(timestamps))) + self.rng.normal(0, 5, len(timestamps))).clip(10, 100).tolist()
            )
        ]
    
    def _generate_lb_metrics(self, name: str, timestamps: List[datetime]) -> List[Metric]:
        """Generate metrics for load balancer."""
        return [
            Metric(
                name="request_rate",
                component=ComponentType.LOAD_BALANCER,
                timestamps=timestamps,
                values=(1000 + 200 * np.sin(np.linspace(0, 10, len(timestamps))) + self.rng.normal(0, 50, len(timestamps))).clip(100, 5000).tolist()
            ),
            Metric(
                name="error_rate",
                component=ComponentType.LOAD_BALANCER,
                timestamps=timestamps,
                values=(0.1 + 0.05 * np.sin(np.linspace(0, 15, len(timestamps))) + self.rng.normal(0, 0.1, len(timestamps))).clip(0, 5).tolist()
            )
        ]
    
    def inject_anomalies(self, metrics: List[Metric], anomaly_time: datetime, issue_type: IssueType) -> List[Metric]:
        """Inject anomalies into metrics based on the issue type."""
        anomaly_metrics = []
        
        for metric in metrics:
            if issue_type == IssueType.CPU and metric.name == "cpu_usage":
                # Create a spike in CPU usage
                new_values = metric.values.copy()
                anomaly_idx = self._find_nearest_timestamp(metric.timestamps, anomaly_time)
                if anomaly_idx is not None:
                    new_values[anomaly_idx:] = [min(100, v * 2.5) for v in new_values[anomaly_idx:]]
                    # Use model_dump() instead of dict() for Pydantic v2
                    metric_dict = metric.model_dump()
                    metric_dict["values"] = new_values
                    anomaly_metrics.append(Metric(**metric_dict))
                    continue
            
            elif issue_type == IssueType.MEMORY and metric.name == "memory_usage":
                # Create a memory leak pattern
                new_values = metric.values.copy()
                anomaly_idx = self._find_nearest_timestamp(metric.timestamps, anomaly_time)
                if anomaly_idx is not None:
                    for i in range(anomaly_idx, len(new_values)):
                        new_values[i] = min(95, new_values[i] + (i - anomaly_idx) * 0.5)
                    # Use model_dump() instead of dict() for Pydantic v2
                    metric_dict = metric.model_dump()
                    metric_dict["values"] = new_values
                    anomaly_metrics.append(Metric(**metric_dict))
                    continue
            
            elif issue_type == IssueType.LATENCY and "latency" in metric.name:
                # Increase latency
                new_values = [v * 3 for v in metric.values]
 # Use model_dump() instead of dict() for Pydantic v2
                metric_dict = metric.model_dump()
                metric_dict["values"] = new_values
                anomaly_metrics.append(Metric(**metric_dict))
                continue
            
            elif issue_type == IssueType.ERROR_RATE and "error_rate" in metric.name:
                # Simulate high error rates
                new_values = metric.values.copy()
                anomaly_idx = self._find_nearest_timestamp(metric.timestamps, anomaly_time)
                if anomaly_idx is not None:
                    new_values[anomaly_idx:] = [min(50, v * 10) for v in new_values[anomaly_idx:]]
                    metric_dict = metric.model_dump()
                    metric_dict["values"] = new_values
                    anomaly_metrics.append(Metric(**metric_dict))
                    continue
            
            elif issue_type == IssueType.CONNECTION and metric.name in ["active_connections", "cache_hit_rate"]:
                # Simulate connection drops
                new_values = [v * 0.3 for v in metric.values]
                metric_dict = metric.model_dump()
                metric_dict["values"] = new_values
                anomaly_metrics.append(Metric(**metric_dict))
                continue
            
            elif issue_type == IssueType.TIMEOUT and "latency" in metric.name:
                # Simulate timeouts with high latency
                new_values = [v * 10 for v in metric.values]
                # Use model_dump() instead of dict() for Pydantic v2
                metric_dict = metric.model_dump()
                metric_dict["values"] = new_values
                anomaly_metrics.append(Metric(**metric_dict))
                continue
            
            # If no anomaly applied, keep the original metric
            anomaly_metrics.append(metric)
        
        return anomaly_metrics
    
    def _find_nearest_timestamp(self, timestamps: List[datetime], target: datetime) -> Optional[int]:
        """Find the index of the nearest timestamp to the target."""
        if not timestamps:
            return None
        
        # Convert to timestamps for comparison
        target_ts = target.timestamp()
        timestamps_ts = [ts.timestamp() for ts in timestamps]
        
        # Find the index of the closest timestamp
        closest_idx = min(range(len(timestamps_ts)), key=lambda i: abs(timestamps_ts[i] - target_ts))
        return closest_idx

class LLMAnalyzer:
    """LLM-based analyzer for root cause analysis using Claude."""
    
    def __init__(self):
        self.llm = self._get_llm()
    
    def _get_llm(self):
        """Initialize the Claude client using environment configuration."""
        import os
        
        # Log environment variables for debugging
        logger.debug("Environment variables:")
        for var in ['LLM_MODEL', 'LLM_TEMPERATURE', 'LLM_MAX_TOKENS', 'ANTHROPIC_API_KEY']:
            logger.debug(f"  {var}: {'*****' if 'KEY' in var else os.getenv(var, 'Not set')}")
        
        try:
            from langchain_anthropic import ChatAnthropic
            
            model = os.getenv('LLM_MODEL', 'claude-sonnet-4-20250514')
            temperature = float(os.getenv('LLM_TEMPERATURE', '0.7'))
            max_tokens = int(os.getenv('LLM_MAX_TOKENS', '4000'))
            api_key = os.getenv('ANTHROPIC_API_KEY')
            
            if not api_key:
                error_msg = "ANTHROPIC_API_KEY not found in environment"
                logger.error(error_msg)
                raise ValueError(error_msg)
            
            logger.info(f"Initializing Claude client with model: {model}")
            
            client = ChatAnthropic(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                api_key=api_key
            )
            
            logger.info("Successfully initialized Claude client")
            return client
                
        except ImportError as e:
            logger.error(f"Required package not found: {e}")
            logger.info("Please install the required package with:")
            logger.info("pip install langchain-anthropic")
            return None
            
        except Exception as e:
            logger.error(f"Error initializing Claude client: {str(e)}", exc_info=True)
            return None
    
    def analyze_root_cause(self, alerts, metrics):
        """
        Analyze alerts and metrics to identify root causes using Claude.
        Includes cross-system correlation and detailed reasoning.
        
        Args:
            alerts: List of Alert objects
            metrics: Dictionary of metric data
            
        Returns:
            dict: Analysis results with root cause, correlations, and recommendations
        """
        if not self.llm:
            return self._mock_analysis(alerts, metrics)
            
        try:
            # Prepare the prompt with enhanced context
            prompt = self._build_analysis_prompt(alerts, metrics)
            
            # Call Claude API with streaming for better debugging
            logger.info("Sending analysis request to Claude...")
            response = self.llm.invoke(prompt)
            
            # Parse and validate the response
            analysis = self._parse_llm_response(response.content)
            
            # Add correlation analysis if not present
            if 'correlations' not in analysis:
                analysis['correlations'] = self._analyze_cross_system_correlations(alerts, metrics)
            
            # Ensure we have a confidence score
            if 'confidence' not in analysis:
                analysis['confidence'] = self._calculate_confidence_score(analysis, alerts, metrics)
            
            logger.info(f"Analysis completed with confidence: {analysis.get('confidence', 0):.1%}")
            return analysis
            
        except Exception as e:
            logger.error(f"Error in Claude analysis: {str(e)}")
            logger.exception("Full traceback:")
            return self._mock_analysis(alerts, metrics)
            
    def _analyze_cross_system_correlations(self, alerts, metrics):
        """Analyze correlations between different systems based on alerts and metrics."""
        correlations = []
        
        # Group alerts by component
        components = {}
        for alert in alerts:
            component = alert.labels.get('component', 'unknown')
            if component not in components:
                components[component] = []
            components[component].append(alert)
        
        # Check for temporal correlations
        alert_times = [alert.timestamp for alert in alerts]
        time_range = max(alert_times) - min(alert_times) if alert_times else timedelta(0)
        
        # If alerts are within 5 minutes, consider them correlated
        if time_range.total_seconds() <= 300:  # 5 minutes
            correlated_components = list(components.keys())
            if len(correlated_components) > 1:
                correlation = {
                    'type': 'temporal',
                    'components': correlated_components,
                    'time_window_seconds': time_range.total_seconds(),
                    'description': f"Alerts from {', '.join(correlated_components)} occurred within {time_range.seconds//60} minutes"
                }
                correlations.append(correlation)
        
        # Check for metric correlations
        if 'api_latency' in metrics and 'db_query_time' in metrics:
            # Simple correlation: if API latency and DB query time both spiked
            if metrics['api_latency'].get('is_anomalous', False) and metrics['db_query_time'].get('is_anomalous', False):
                correlation = {
                    'type': 'metric',
                    'metrics': ['api_latency', 'db_query_time'],
                    'description': 'API latency and DB query time both show anomalies',
                    'suggested_relation': 'High database query times may be causing increased API latency'
                }
                correlations.append(correlation)
        
        return correlations
        
    def _calculate_confidence_score(self, analysis, alerts, metrics):
        """Calculate a confidence score based on the analysis results."""
        # Base confidence on number of correlated systems
        num_components = len(set(alert.labels.get('component', 'unknown') for alert in alerts))
        correlation_factor = min(1.0, 0.1 + (num_components * 0.2))  # 0.3-0.9 based on components
        
        # Adjust based on metric anomalies
        anomaly_count = sum(1 for m in metrics.values() if m.get('is_anomalous', False))
        anomaly_factor = min(1.0, 0.5 + (anomaly_count * 0.1))  # 0.5-1.0 based on anomalies
        
        # Combine factors (weighted average)
        confidence = (correlation_factor * 0.6) + (anomaly_factor * 0.4)
        
        # Cap at 0.95 to account for uncertainty
        return min(0.95, confidence)   
    def _analyze_correlations(self, metrics: List[Dict]) -> List[Dict]:
        """Analyze correlations between different system metrics."""
        correlations = []
        
        # Group metrics by component and type
        component_metrics = {}
        for metric in metrics:
            if metric['component'] not in component_metrics:
                component_metrics[metric['component']] = {}
            component_metrics[metric['component']][metric['name']] = metric
        
        # Look for cross-component patterns
        if 'app_server' in component_metrics and 'redis' in component_metrics:
            # Check for app server latency causing Redis timeouts
            if 'request_latency' in component_metrics['app_server'] and \
               'command_latency' in component_metrics['redis']:
                app_latency = component_metrics['app_server']['request_latency']
                redis_latency = component_metrics['redis']['command_latency']
                if max(redis_latency['values']) > 100:  # ms
                    correlations.append({
                        'type': 'app_redis_latency_correlation',
                        'confidence': 0.8,
                        'description': 'High Redis command latency correlates with app server request latency',
                        'components': ['app_server', 'redis']
                    })
        
        if 'app_server' in component_metrics and 'mysql' in component_metrics:
            # Check for DB query issues
            if 'db_query_latency' in component_metrics['app_server'] and \
               'active_connections' in component_metrics['mysql']:
                db_latency = component_metrics['app_server']['db_query_latency']
                connections = component_metrics['mysql']['active_connections']
                if max(db_latency['values']) > 200:  # ms
                    correlations.append({
                        'type': 'db_connection_contention',
                        'confidence': 0.75,
                        'description': 'High database query latency with increasing connection count',
                        'components': ['app_server', 'mysql']
                    })
        
        return correlations

    async def analyze_root_cause(self, alerts: List[Dict], metrics: List[Dict]) -> Dict:
        """Analyze the root cause using Claude with cross-system correlation."""
        # First analyze correlations between metrics
        correlations = self._analyze_correlations(metrics)
        
        # Build the prompt with alerts, metrics, and correlations
        prompt_data = self._build_analysis_prompt(alerts, metrics)
        
        # Start building the prompt string
        prompt = ""
        
        # Add alerts to the prompt
        prompt += "ALERTS:\n"
        for alert in alerts:
            # Access Alert object attributes using dot notation
            timestamp = alert.timestamp.strftime('%Y-%m-%d %H:%M:%S') if hasattr(alert.timestamp, 'strftime') else str(alert.timestamp)
            prompt += f"- [{timestamp}] {alert.name} (Severity: {alert.severity.upper()}, Component: {alert.component.value if hasattr(alert.component, 'value') else alert.component})\n"
            
            # Access details using dot notation
            if alert.details and isinstance(alert.details, dict):
                for k, v in alert.details.items():
                    prompt += f"  - {k}: {v}\n"
        
        # Add metrics summary
        prompt += "\nKEY METRICS (last 30 minutes):\n"
        metric_groups = {}
        for metric in metrics:
            if metric['name'] in ['cpu_usage', 'memory_usage', 'latency', 'error_rate', 'active_connections', 'command_latency', 'db_query_latency', 'request_latency']:
                if metric['component'] not in metric_groups:
                    metric_groups[metric['component']] = []
                metric_groups[metric['component']].append(metric)
        
        for component, mlist in metric_groups.items():
            prompt += f"\n{component.upper()}:"
            for metric in mlist:
                values = metric['values'][-6:]  # Last 6 data points (30 mins if 5-min interval)
                min_v = min(values) if values else 0
                max_v = max(values) if values else 0
                avg_v = sum(values) / len(values) if values else 0
                
                unit = "%" if metric['name'] in ['cpu_usage', 'memory_usage'] else "ms" if "latency" in metric['name'] else ""
                prompt += f"\n- {metric['name']}: avg={avg_v:.1f}{unit}, min={min_v:.1f}{unit}, max={max_v:.1f}{unit}"
        
        # Add cross-system correlations
        prompt += "\n\nCROSS-SYSTEM CORRELATIONS:\n"
        if correlations:
            for corr in correlations:
                prompt += f"- {corr['description']} (Confidence: {corr['confidence']*100:.0f}%)\n"
        else:
            prompt += "- No strong cross-system correlations detected\n"
        
        # Add analysis instructions
        prompt += """

ANALYSIS INSTRUCTIONS:
1. First identify any clear patterns or anomalies in the metrics
2. Correlate alerts with metric anomalies and cross-system correlations
3. Consider the system architecture and how components interact
4. Identify the most likely root cause component and issue type
5. Provide specific evidence from the metrics and correlations
6. Recommend targeted remediation steps

Format your response as a JSON object with this structure:
{
    "root_cause": {
        "component": "app_server|redis|mysql|bigquery|load_balancer",
        "issue_type": "cpu|memory|latency|error_rate|connection|timeout",
        "confidence": 0.0-1.0,
        "evidence": [
            "Specific metric values or patterns that support the conclusion",
            "Correlations between system components",
            "Timing of alerts and metric changes"
        ]
    },
    "recommended_actions": [
        "Immediate steps to mitigate the issue",
        "Long-term remediation actions",
        "Monitoring improvements"
    ]
}"""
        
        # For now, return the mock analysis
        return self._mock_analysis(alerts, metrics)

    def _build_analysis_prompt(self, alerts: List[Dict], metrics: List[Dict]) -> Dict:
        """Build a structured prompt for the LLM."""
        return {
            "alerts": alerts,
            "metrics_summary": self._summarize_metrics(metrics),
            "instructions": """
            Analyze the alerts and metrics to determine the root cause of the issue.
            Consider the following:
            1. Which component is most likely the source of the problem?
            2. What is the nature of the issue (e.g., high CPU, memory leak, network issue)?
            3. What evidence supports this conclusion?
            4. What are the recommended remediation steps?
            
            Provide your response in the following JSON format:
            {
                "root_cause": {
                    "component": "component_name",
                    "issue_type": "issue_type",
                    "confidence": 0.0-1.0,
                    "evidence": ["evidence1", "evidence2", ...]
                },
                "recommended_actions": ["action1", "action2", ...]
            }
            """
        }
    
    def _summarize_metrics(self, metrics: List[Dict]) -> Dict:
        """Create a summary of metrics for the LLM prompt."""
        summary = {}
        for metric in metrics:
            component = metric["component"]
            name = metric["name"]
            values = metric["values"]
            
            if component not in summary:
                summary[component] = {}
            
            # Calculate some basic statistics
            if values:
                summary[component][name] = {
                    "min": min(values),
                    "max": max(values),
                    "avg": sum(values) / len(values),
                    "latest": values[-1]
                }
        
        return summary
    
    def _parse_llm_response(self, response_text):
        """Parse Claude's response into a structured format with enhanced error handling."""
        try:
            # First try to extract JSON from markdown code block
            import json
            import re
            
            # Look for JSON code blocks
            json_match = re.search(r'```(?:json)?\n({.*?})\n```', response_text, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group(1))
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse JSON from code block: {e}")
                    # Continue to try other parsing methods
            
            # Try to find any JSON object in the response
            try:
                # Look for the first { and last } to extract potential JSON
                start_idx = response_text.find('{')
                end_idx = response_text.rfind('}')
                if start_idx >= 0 and end_idx > start_idx:
                    json_str = response_text[start_idx:end_idx+1]
                    return json.loads(json_str)
            except (json.JSONDecodeError, ValueError) as e:
                logger.debug(f"Failed to extract JSON: {e}")
            
            # Fall back to structured text parsing
            logger.info("Falling back to text parsing for LLM response")
            result = {
                'root_cause': {
                    'summary': 'Unknown',
                    'confidence': 0.5,
                    'components_affected': []
                },
                'evidence': [],
                'impact': {
                    'current': 'Unknown',
                    'potential': 'Unknown',
                    'risk_level': 'medium'
                },
                'recommendations': {
                    'immediate': [],
                    'short_term': [],
                    'long_term': []
                },
                'correlations': []
            }
            
            # Parse the response line by line
            current_section = None
            for line in response_text.split('\n'):
                line = line.strip()
                if not line:
                    continue
                    
                # Section headers
                if line.lower().startswith('## '):
                    section = line[3:].lower().strip()
                    if 'root cause' in section:
                        current_section = 'root_cause'
                    elif 'evidence' in section:
                        current_section = 'evidence'
                    elif 'impact' in section:
                        current_section = 'impact'
                    elif 'recommend' in section:
                        current_section = 'recommendations'
                    elif 'correlation' in section:
                        current_section = 'correlations'
                    continue
                
                # Skip list markers and numbering
                line = re.sub(r'^[\d\-•*]+\s*', '', line).strip()
                if not line:
                    continue
                
                # Parse based on current section
                if current_section == 'root_cause':
                    if ':' in line:
                        key, value = [s.strip() for s in line.split(':', 1)]
                        key = key.lower()
                        if 'summary' in key:
                            result['root_cause']['summary'] = value
                        elif 'confidence' in key:
                            try:
                                conf = float(re.search(r'[0-9.]+', value).group())
                                if '%' in value:
                                    conf /= 100.0
                                result['root_cause']['confidence'] = min(1.0, max(0.0, conf))
                            except (ValueError, AttributeError):
                                pass
                        elif 'component' in key:
                            result['root_cause']['components_affected'] = [c.strip() for c in value.split(',')]
                
                elif current_section == 'evidence' and line and line not in result['evidence']:
                    result['evidence'].append(line)
                
                elif current_section == 'impact':
                    if ':' in line:
                        key, value = [s.strip() for s in line.split(':', 1)]
                        key = key.lower()
                        if 'current' in key:
                            result['impact']['current'] = value
                        elif 'potential' in key:
                            result['impact']['potential'] = value
                        elif 'risk' in key:
                            risk = value.lower()
                            if 'high' in risk:
                                result['impact']['risk_level'] = 'high'
                            elif 'low' in risk:
                                result['impact']['risk_level'] = 'low'
                
                elif current_section == 'recommendations':
                    if line and ':' in line:
                        rec_type, rec = [s.strip() for s in line.split(':', 1)]
                        rec_type = rec_type.lower()
                        if 'immediate' in rec_type:
                            result['recommendations']['immediate'].append(rec)
                        elif 'short' in rec_type:
                            result['recommendations']['short_term'].append(rec)
                        elif 'long' in rec_type:
                            result['recommendations']['long_term'].append(rec)
                        else:
                            result['recommendations']['immediate'].append(line)
                    elif line:
                        result['recommendations']['immediate'].append(line)
                
                elif current_section == 'correlations' and line and ':' in line:
                    try:
                        parts = [p.strip() for p in line.split(':', 1)]
                        if len(parts) == 2:
                            corr_type, desc = parts
                            corr = {
                                'type': corr_type.lower(),
                                'description': desc,
                                'components': re.findall(r'\b[a-zA-Z0-9_]+\b', desc)
                            }
                            result['correlations'].append(corr)
                    except Exception as e:
                        logger.debug(f"Error parsing correlation: {e}")
            
            # Ensure we have at least some basic structure
            if not result['evidence'] and 'evidence' in response_text.lower():
                # Try to extract evidence as fallback
                evidence_section = re.search(r'evidence:?(.*?)(?:##|$)', response_text, re.DOTALL | re.IGNORECASE)
                if evidence_section:
                    evidence_text = evidence_section.group(1).strip()
                    if evidence_text:
                        result['evidence'] = [e.strip() for e in evidence_text.split('\n') if e.strip()]
            
            return result
            
        except Exception as e:
            logger.error(f"Error parsing LLM response: {str(e)}")
            logger.debug(f"Response text: {response_text}")
            return {
                'root_cause': {
                    'summary': f'Error parsing analysis: {str(e)}',
                    'confidence': 0.0,
                    'components_affected': ['system']
                },
                'evidence': [f'Error details: {str(e)}'],
                'impact': {
                    'current': 'Analysis unavailable',
                    'potential': 'Unknown',
                    'risk_level': 'high'
                },
                'recommendations': {
                    'immediate': ['Check system logs for details', 'Review alert patterns manually'],
                    'short_term': ['Update analysis configuration'],
                    'long_term': ['Improve error handling in analysis pipeline']
                },
                'correlations': [],
                '_raw_response': response_text[:500] + ('...' if len(response_text) > 500 else '')
            }

    def _mock_analysis(self, alerts, metrics):
        """Generate a realistic mock analysis for testing when LLM is not available."""
        from collections import Counter
        from datetime import datetime, timedelta
        
        # Analyze alerts
        issue_types = [alert.issue_type.value if hasattr(alert.issue_type, 'value') else str(alert.issue_type) for alert in alerts]
        components = [alert.component.value if hasattr(alert.component, 'value') else str(alert.component) for alert in alerts]
        
        most_common_issue = Counter(issue_types).most_common(1)[0][0] if issue_types else 'high_latency'
        most_common_component = Counter(components).most_common(1)[0][0] if components else 'app_server'
        
        # Create a basic analysis
        analysis = {
            'root_cause': {
                'summary': f"{most_common_issue.replace('_', ' ').title()} in {most_common_component}",
                'confidence': 0.75,
                'components_affected': [most_common_component]
            },
            'evidence': [
                f"Detected {len(alerts)} related alerts",
                f"Most common issue type: {most_common_issue}",
                f"Affected component: {most_common_component}"
            ],
            'impact': {
                'current': 'Moderate impact on system performance',
                'potential': 'Could lead to service degradation if not addressed',
                'risk_level': 'medium'
            },
            'recommendations': {
                'immediate': [
                    'Check system logs for detailed error messages',
                    'Verify resource utilization on affected components',
                    'Check for any recent deployments or changes'
                ],
                'short_term': [
                    'Implement additional monitoring for early detection',
                    'Review and optimize resource allocation'
                ],
                'long_term': [
                    'Consider architectural improvements to increase resilience',
                    'Implement auto-scaling for better resource management'
                ]
            },
            'correlations': []
        }
        
        # Add metric-based insights if available
        if metrics:
            # Metrics is a list of dicts, find all with is_anomalous=True
            anomalous_metrics = [m['name'] for m in metrics if m.get('is_anomalous', False)]
            if anomalous_metrics:
                analysis['evidence'].append(f"Anomalous metrics detected: {', '.join(anomalous_metrics)}")
                
                # Add correlation if we have both API and DB metrics
                has_api = any('api' in m.get('name', '').lower() for m in metrics if m.get('is_anomalous', False))
                has_db = any('db' in m.get('name', '').lower() or 'database' in m.get('name', '').lower() 
                           for m in metrics if m.get('is_anomalous', False))
                
                if has_api and has_db:
                    analysis['correlations'].append({
                        'type': 'metric',
                        'description': 'API and Database metrics both show anomalies',
                        'components': ['api', 'database'],
                        'suggested_relation': 'Database performance issues may be affecting API response times'
                    })
        
        # Add temporal correlation if multiple components affected
        if len(set(components)) > 1:
            analysis['correlations'].append({
                'type': 'temporal',
                'description': f'Alerts from {len(set(components))} components occurred within a short time window',
                'components': list(set(components)),
                'time_window': '5 minutes'
            })
        
        return analysis

    def analyze_alerts(self, alerts):
        issue_types = [alert.get('issue_type', 'unknown') for alert in alerts]
        components = [alert.get('component', 'unknown') for alert in alerts]
        
        # Determine most common issue type and component
        from collections import Counter
        most_common_issue = Counter(issue_types).most_common(1)[0][0] if issue_types else 'high_latency'
        most_common_component = Counter(components).most_common(1)[0][0] if components else 'app_server'
        
        # Generate realistic analysis based on issue type
        analysis = {
            "root_cause": {
                "component": most_common_component,
                "issue_type": most_common_issue,
                "confidence": 0.85,
                "evidence": [
                    f"Multiple {most_common_issue} alerts detected in {most_common_component}",
                    "Correlated metrics show abnormal patterns during the alert period"
                ]
            },
            "recommended_actions": [
                f"Investigate {most_common_component} for potential {most_common_issue} issues",
                "Check system logs for related errors",
                "Review recent deployments or configuration changes",
                "Consider scaling resources if the issue persists"
            ],
            "correlation_insights": [
                "Issue appears to be isolated to the application layer",
                "No immediate database or infrastructure issues detected"
            ]
        }
        
        # Add specific recommendations based on issue type
        if most_common_issue == 'high_cpu':
            analysis["recommended_actions"].extend([
                "Check for CPU-intensive processes",
                "Review application code for potential infinite loops or inefficient algorithms"
            ])
        elif most_common_issue == 'high_memory':
            analysis["recommended_actions"].extend([
                "Check for memory leaks in the application",
                "Review memory allocation patterns"
            ])
            
        return analysis
        issue_type = main_alert.get("issue_type", "unknown")
        
        return {
            "root_cause": {
                "component": component,
                "issue_type": issue_type,
                "confidence": 0.8,
                "evidence": [
                    f"Received {main_alert.get('severity', 'unknown')} alert for {component}",
                    f"Alert indicates {issue_type.replace('_', ' ')}",
                    "This appears to be the primary issue based on alert severity"
                ]
            },
            "recommended_actions": [
                f"Investigate the {component} for {issue_type.replace('_', ' ')}",
                "Check system logs for additional context",
                "Consider scaling or restarting the affected service"
            ]
        }

class PlaybookGenerator:
    """Generates remediation playbooks based on root cause analysis."""
    
    def generate_playbook(self, analysis: Dict) -> Dict:
        """Generate a remediation playbook based on the analysis."""
        root_cause = analysis.get("root_cause", {})
        component = root_cause.get("component", "unknown").lower()
        issue_type = root_cause.get("issue_type", "unknown").lower()
        
        # Default playbook
        playbook = {
            "title": f"Remediation for {component} {issue_type}",
            "description": "Follow these steps to resolve the issue",
            "steps": [
                "1. Acknowledge the alert in the monitoring system",
                "2. Check the system status page for ongoing incidents",
                "3. Review the application and system logs"
            ],
            "escalation_path": [
                "If the issue persists after 15 minutes, notify the on-call engineer",
                "If not resolved in 30 minutes, escalate to the team lead"
            ]
        }
        
        # Add component-specific steps
        if "redis" in component:
            playbook["steps"].extend([
                "4. Check Redis memory usage and eviction policies",
                "5. Look for slow queries or large keys",
                "6. Consider scaling up the Redis instance if needed"
            ])
        elif "mysql" in component:
            playbook["steps"].extend([
                "4. Check for long-running queries",
                "5. Review database connection pool settings",
                "6. Consider optimizing slow queries or adding indexes"
            ])
        elif "app" in component or "server" in component:
            playbook["steps"].extend([
                "4. Check application logs for errors",
                "5. Review resource usage (CPU, memory, disk I/O)",
                "6. Consider restarting the service if needed"
            ])
        
        # Add issue-specific steps
        if "cpu" in issue_type:
            playbook["steps"].extend([
                "7. Identify processes consuming high CPU",
                "8. Check for infinite loops or inefficient code"
            ])
        elif "memory" in issue_type:
            playbook["steps"].extend([
                "7. Check for memory leaks",
                "8. Review garbage collection logs"
            ])
        elif "latency" in issue_type:
            playbook["steps"].extend([
                "7. Check network latency between services",
                "8. Review database query performance"
            ])
        
        return playbook

class DemoRunner:
    """Runs the root cause analysis demo."""
    
    def __init__(self):
        self.data_generator = MockDataGenerator(seed=42)
        self.llm_analyzer = LLMAnalyzer()
        self.playbook_generator = PlaybookGenerator()
    
    async def run_demo(self, issue_type: IssueType):
        """Run the demo with a specific issue type."""
        logger.info(f"Starting demo with issue type: {issue_type.value}")
        
        # Generate a time range (last 1 hour in 1-minute intervals)
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=1)
        anomaly_time = start_time + timedelta(minutes=30)  # Inject anomaly at 30 minutes
        
        # Generate normal metrics
        logger.info("Generating metrics...")
        metrics = self.data_generator.generate_metrics(start_time, end_time)
        
        # Inject anomalies
        logger.info(f"Injecting {issue_type.value} anomaly...")
        metrics = self.data_generator.inject_anomalies(metrics, anomaly_time, issue_type)
        
        # Generate alerts based on the metrics
        logger.info("Generating alerts...")
        alerts = self._generate_alerts(metrics, issue_type, anomaly_time)
        
        # Analyze correlations between systems
        logger.info("Analyzing cross-system correlations...")
        correlations = self._analyze_correlations([m.dict() for m in metrics])
        
        if correlations:
            logger.info(f"Found {len(correlations)} potential cross-system correlations:")
            for corr in correlations:
                logger.info(f"- {corr['description']} (Confidence: {corr['confidence']*100:.0f}%)")
        
        # Analyze root cause using LLM with correlation context
        logger.info("Analyzing root cause with LLM...")
        analysis = await self.llm_analyzer.analyze_root_cause(
            [a.dict() for a in alerts],
            [m.dict() for m in metrics]
        )
        
        # Add correlations to the analysis result
        analysis['correlations'] = correlations
        
        # Generate a playbook
        logger.info("Generating playbook...")
        playbook = self.playbook_generator.generate_playbook(analysis)
        
        # Print results
        print("\n=== Root Cause Analysis ===")
        print(json.dumps(analysis, indent=2))
        
        print("\n=== Remediation Playbook ===")
        print(f"Title: {playbook['title']}")
        print(f"Description: {playbook['description']}")
        print("\nSteps:")
        for step in playbook['steps']:
            print(f"- {step}")
        
        print("\nEscalation Path:")
        for step in playbook['escalation_path']:
            print(f"- {step}")
        
        # Plot the metrics, alerts, and correlations
        plot_path = self._plot_metrics(metrics, alerts, issue_type, correlations)
        logger.info(f"Generated metrics plot: {plot_path}")
        
        # Print correlation insights
        if correlations:
            logger.info("\n=== CROSS-SYSTEM CORRELATIONS ===")
            for corr in correlations:
                logger.info(f"• {corr['description']}")
                logger.info(f"  Affected components: {', '.join(corr['components'])}")
                logger.info(f"  Confidence: {corr['confidence']*100:.0f}%")
                logger.info("")
    
    def _generate_alerts(self, metrics: List[Metric], issue_type: IssueType, timestamp: datetime) -> List[Alert]:
        """Generate alerts based on the injected anomalies."""
        alerts = []
        
        # Create a main alert for the issue
        # Find a valid component for this alert
        valid_component = next((m.component for m in metrics if m.component), ComponentType.APP_SERVER)
        alerts.append(Alert(
            id=f"alert-{issue_type.value}-{int(timestamp.timestamp())}",
            name=f"{issue_type.value.replace('_', ' ').title()} Detected",
            component=valid_component,
            issue_type=issue_type,
            severity="high",
            timestamp=timestamp,
            details={"injected_anomaly": True}
        ))
        
        # Add related alerts
        if issue_type == IssueType.CPU:
            alerts.append(Alert(
                id=f"alert-cpu-{int(timestamp.timestamp())}",
                name="High CPU Usage",
                component=next((m.component for m in metrics if m.component == ComponentType.APP_SERVER), ComponentType.APP_SERVER),
                issue_type=IssueType.CPU,
                severity="warning",
                timestamp=timestamp - timedelta(seconds=30),
                details={"metric": "cpu_usage", "value": "95%"}
            ))
        
        return alerts
    
    def _analyze_correlations(self, metrics: List[Dict]) -> List[Dict]:
        """Analyze correlations between different system metrics."""
        correlations = []
        
        # Group metrics by component and type
        component_metrics = {}
        for metric in metrics:
            if metric['component'] not in component_metrics:
                component_metrics[metric['component']] = {}
            component_metrics[metric['component']][metric['name']] = metric
        
        # Look for cross-component patterns
        if 'app_server' in component_metrics and 'redis' in component_metrics:
            # Check for app server latency causing Redis timeouts
            if 'request_latency' in component_metrics['app_server'] and \
               'command_latency' in component_metrics['redis']:
                app_latency = component_metrics['app_server']['request_latency']
                redis_latency = component_metrics['redis']['command_latency']
                if max(redis_latency['values']) > 100:  # ms
                    correlations.append({
                        'type': 'app_redis_latency_correlation',
                        'confidence': 0.8,
                        'description': 'High Redis command latency correlates with app server request latency',
                        'components': ['app_server', 'redis']
                    })
        
        if 'app_server' in component_metrics and 'mysql' in component_metrics:
            # Check for DB query issues
            if 'db_query_latency' in component_metrics['app_server'] and \
               'active_connections' in component_metrics['mysql']:
                db_latency = component_metrics['app_server']['db_query_latency']
                connections = component_metrics['mysql']['active_connections']
                if max(db_latency['values']) > 200:  # ms
                    correlations.append({
                        'type': 'db_connection_contention',
                        'confidence': 0.75,
                        'description': 'High database query latency with increasing connection count',
                        'components': ['app_server', 'mysql']
                    })
        
        return correlations
    
    def _plot_metrics(self, metrics: List[Metric], alerts: List[Alert], issue_type: IssueType, correlations: List[Dict] = None):
        """Plot the metrics, highlight anomalies, and show correlations."""
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates
        from matplotlib.patches import Patch
        
        # Group metrics by component and name
        metrics_by_component = {}
        for metric in metrics:
            if metric.component not in metrics_by_component:
                metrics_by_component[metric.component] = {}
            metrics_by_component[metric.component][metric.name] = metric
            
        # Create a color map for different components
        component_colors = {
            'app_server': '#1f77b4',
            'redis': '#ff7f0e',
            'mysql': '#2ca02c',
            'load_balancer': '#d62728',
            'bigquery': '#9467bd'
        }
        
        # Create a figure with subplots for each component
        fig, axes = plt.subplots(len(metrics_by_component), 1, 
                               figsize=(14, 4 * len(metrics_by_component)),
                               sharex=True)
        
        if len(metrics_by_component) == 1:
            axes = [axes]
        
        # Create a timeline of events
        all_events = []
        
        for (component, component_metrics), ax in zip(metrics_by_component.items(), axes):
            ax.set_title(f"{component.upper()} Metrics", fontsize=12, pad=10)
            
            # Plot each metric for this component with appropriate scaling
            for metric_name, metric in component_metrics.items():
                color = component_colors.get(component, '#000000')
                line, = ax.plot(metric.timestamps, metric.values, 
                              label=f"{metric_name}",
                              color=color,
                              linewidth=2,
                              alpha=0.8)
                
                # Add metric events
                if len(metric.timestamps) > 0:
                    max_val = max(metric.values) if metric.values else 0
                    if max_val > 0:  # Only add if we have data
                        event_time = metric.timestamps[-1]
                        all_events.append({
                            'time': event_time,
                            'component': component,
                            'metric': metric_name,
                            'value': max_val,
                            'color': color
                        })
            
            # Highlight alert periods
            for alert in alerts:
                if alert.component == component:
                    alert_time = alert.timestamp if isinstance(alert.timestamp, datetime) else datetime.fromisoformat(alert.timestamp)
                    ax.axvline(x=alert_time, color='#ff0000', linestyle='--', alpha=0.7, linewidth=1.5)
                    
                    # Add alert to events
                    all_events.append({
                        'time': alert_time,
                        'component': component,
                        'metric': 'ALERT',
                        'value': 0,
                        'color': '#ff0000'
                    })
            
            # Add correlation indicators
            if correlations:
                for corr in correlations:
                    if component in corr.get('components', []):
                        # Find the latest timestamp for this component
                        latest_time = max(metric.timestamps[-1] for metric in component_metrics.values() if metric.timestamps)
                        ax.axvspan(latest_time - timedelta(minutes=5), 
                                  latest_time + timedelta(minutes=5), 
                                  color='yellow', alpha=0.2)
            
            ax.legend(loc='upper left', fontsize=8)
            ax.grid(True, linestyle='--', alpha=0.6)
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            ax.set_ylabel('Value', fontsize=9)
            ax.tick_params(axis='both', which='major', labelsize=8)
        
        # Add a timeline of events at the bottom
        if all_events:
            # Sort events by time
            all_events.sort(key=lambda x: x['time'] if x['time'] else datetime.min)
            
            # Create a timeline axis
            timeline_ax = fig.add_axes([0.1, 0.05, 0.8, 0.03])
            timeline_ax.set_xlim(axes[0].get_xlim())
            timeline_ax.set_ylim(0, 1)
            timeline_ax.axis('off')
            
            # Plot events
            for i, event in enumerate(all_events):
                if not event['time']:
                    continue
                    
                x_pos = mdates.date2num(event['time'])
                timeline_ax.plot([x_pos, x_pos], [0.1, 0.9], 
                               color=event['color'], 
                               linewidth=1.5,
                               alpha=0.7)
                
                # Add text label for important events
                if event['metric'] == 'ALERT' or i % 3 == 0:  # Sample some events to avoid clutter
                    timeline_ax.text(x_pos, 1.1, 
                                   f"{event['component']}:{event['metric']}", 
                                   rotation=45, ha='right', va='bottom',
                                   fontsize=7, alpha=0.8)
        
        # Add a legend for components
        legend_elements = [
            Patch(facecolor=color, label=comp.upper(), alpha=0.8)
            for comp, color in component_colors.items()
        ]
        fig.legend(handles=legend_elements, 
                  loc='upper right',
                  bbox_to_anchor=(0.99, 0.99),
                  ncol=len(component_colors),
                  fontsize=8)
        
        # Add a title with the issue type
        fig.suptitle(f"System Metrics Analysis - {issue_type.value.replace('_', ' ').title()}", 
                    fontsize=14, y=0.995)
        
        plt.tight_layout(rect=[0, 0.03, 1, 0.97])  # Adjust for suptitle
        
        # Save the plot
        os.makedirs('plots', exist_ok=True)
        plot_path = f"plots/{issue_type.value}_metrics.png"
        plt.savefig(plot_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        return plot_path

async def main():
    """Run the demo with different issue types."""
    demo = DemoRunner()
    
    # Run demo for each issue type
    for issue_type in IssueType:
        print(f"\n{'='*50}")
        print(f"DEMO: {issue_type.value.upper()}")
        print(f"{'='*50}")
        
        try:
            await demo.run_demo(issue_type)
            print("\nPress Enter to continue to the next demo...")
            input()
        except KeyboardInterrupt:
            print("\nDemo interrupted by user.")
            break
        except Exception as e:
            print(f"\nError in demo: {e}")
            import traceback
            traceback.print_exc()
            print("\nPress Enter to continue to the next demo...")
            input()

if __name__ == "__main__":
    asyncio.run(main())
