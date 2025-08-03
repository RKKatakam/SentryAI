#!/usr/bin/env python3
"""
Claude API Demo for Realistic Incident Analysis

This script demonstrates how to use the Claude API to analyze monitoring alerts
and provide realistic root cause analysis.
"""
import os
import asyncio
import json
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Import our monitoring system components
from llm_alert_detector import MCPServer, MonitoringSystemType, Alert
from llm_alert_detector.config import settings

# Load environment variables
load_dotenv()

# Configure logging
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ClaudeAnalyzer:
    """Wrapper around Claude API for incident analysis"""
    
    def __init__(self, model: str = "claude-3-opus-20240229"):
        self.client = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model = model
    
    async def analyze_incident(self, alerts: List[Dict[str, Any]], metrics: Dict[str, Any] = None) -> Dict[str, Any]:
        """Analyze an incident using Claude API"""
        # Prepare the alerts for the prompt
        alerts_text = ""
        for i, alert in enumerate(alerts, 1):
            alerts_text += f"""
            Alert #{i}:
            - Source: {alert['source']}
            - Name: {alert['name']}
            - Severity: {alert['severity']}
            - Status: {alert['status']}
            - Timestamp: {alert['timestamp']}
            - Description: {alert['description']}
            - Metadata: {json.dumps(alert.get('metadata', {}), indent=14)}
            """
        
        # Prepare the metrics for the prompt
        metrics_text = ""
        if metrics:
            metrics_text = "\nRelated Metrics:\n"
            for metric_name, data in metrics.items():
                metrics_text += f"- {metric_name}: {data.get('value')} {data.get('unit', '')}\n"
        
        # Create the prompt for Claude
        prompt = f"""You are a Senior Site Reliability Engineer analyzing a potential production incident.
        
Here are the alerts that have been triggered:

{alerts_text}
{metrics_text}

Please analyze these alerts and provide a detailed root cause analysis with the following structure:

1. Summary of the incident (1-2 sentences)
2. Most likely root cause (be specific and technical)
3. Supporting evidence from the alerts and metrics
4. Confidence level (0-1, where 1 is highest confidence)
5. Recommended immediate actions (numbered list)
6. Recommended long-term remediation (if applicable)

Format your response as a JSON object with these fields:
- summary
- root_cause
- evidence (list of strings)
- confidence (float 0-1)
- immediate_actions (list of strings)
- long_term_remediation (list of strings, optional)

Be concise but thorough in your analysis. Focus on technical details and actionable insights.
"""
        
        try:
            # Call Claude API
            message = await self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                temperature=0.3,
                system="You are an expert SRE with deep knowledge of distributed systems, cloud infrastructure, and incident response. Your analysis is precise, technical, and actionable.",
                messages=[{"role": "user", "content": prompt}]
            )
            
            # Extract and parse the response
            response_text = message.content[0].text
            
            # Try to extract JSON from the response
            try:
                # Look for JSON in code blocks
                import re
                json_match = re.search(r'```(?:json)?\n(.*?)\n```', response_text, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group(1))
                # If no code block, try to parse the whole response as JSON
                return json.loads(response_text)
            except json.JSONDecodeError:
                # If we can't parse as JSON, return the raw text
                return {"analysis": response_text}
                
        except Exception as e:
            logger.error(f"Error calling Claude API: {str(e)}")
            return {
                "error": str(e),
                "message": "Failed to analyze incident with Claude API"
            }

class RealisticMonitoringSystem:
    """Mock monitoring system that generates realistic alert scenarios"""
    
    def __init__(self, system_type: MonitoringSystemType):
        self.system_type = system_type
        self.connected = False
        self.alert_scenarios = self._load_alert_scenarios()
    
    async def connect(self):
        self.connected = True
        return True
    
    async def disconnect(self):
        self.connected = False
    
    def _load_alert_scenarios(self) -> List[Dict]:
        """Load realistic alert scenarios for this system type"""
        now = datetime.now(timezone.utc)
        
        if self.system_type == MonitoringSystemType.GRAFANA:
            return [
                {
                    "id": f"graf-{i}",
                    "name": scenario["name"],
                    "status": "firing",
                    "severity": scenario["severity"],
                    "description": scenario["description"],
                    "timestamp": now - timedelta(minutes=i*5),
                    "metadata": scenario.get("metadata", {}),
                    "metrics": scenario.get("metrics", {})
                }
                for i, scenario in enumerate([
                    {
                        "name": "High CPU Load",
                        "severity": "critical",
                        "description": "CPU usage is above 95% for 10 minutes",
                        "metadata": {
                            "host": "web-prod-1a",
                            "region": "us-west-2",
                            "cpu_usage": 97.5,
                            "threshold": 90.0
                        },
                        "metrics": {
                            "cpu_usage": {
                                "value": 97.5,
                                "unit": "%",
                                "trend": "increasing",
                                "history": [65.2, 72.1, 83.7, 90.2, 95.8, 97.5]
                            },
                            "load_average": {
                                "1m": 8.2,
                                "5m": 6.7,
                                "15m": 4.3
                            }
                        }
                    },
                    {
                        "name": "High Memory Usage",
                        "severity": "warning",
                        "description": "Memory usage is at 87% of capacity",
                        "metadata": {
                            "host": "web-prod-1a",
                            "region": "us-west-2",
                            "memory_used_gb": 27.8,
                            "memory_total_gb": 32.0
                        },
                        "metrics": {
                            "memory_usage": {
                                "value": 86.9,
                                "unit": "%",
                                "trend": "increasing",
                                "history": [45.2, 52.1, 63.7, 70.2, 75.8, 86.9]
                            },
                            "swap_usage": {
                                "used_gb": 2.1,
                                "total_gb": 4.0
                            }
                        }
                    }
                ])
            ]
        
        elif self.system_type == MonitoringSystemType.PROMETHEUS:
            return [
                {
                    "id": f"prom-{i}",
                    "name": scenario["name"],
                    "status": "firing",
                    "severity": scenario["severity"],
                    "description": scenario["description"],
                    "timestamp": now - timedelta(minutes=i*5, seconds=30),
                    "metadata": scenario.get("metadata", {}),
                    "metrics": scenario.get("metrics", {})
                }
                for i, scenario in enumerate([
                    {
                        "name": "High Error Rate",
                        "severity": "critical",
                        "description": "HTTP 5xx error rate is 12.5% (threshold: 1%)",
                        "metadata": {
                            "service": "api-gateway",
                            "namespace": "production",
                            "error_rate": 12.5,
                            "threshold": 1.0,
                            "total_requests": 12450,
                            "error_requests": 1556
                        },
                        "metrics": {
                            "http_requests_total": {
                                "1m_rate": 12450,
                                "5m_rate": 11870,
                                "error_rate": 12.5
                            },
                            "latency_ms": {
                                "p50": 245,
                                "p95": 876,
                                "p99": 1543
                            }
                        }
                    },
                    {
                        "name": "High Latency",
                        "severity": "warning",
                        "description": "95th percentile latency is 1.2s (threshold: 500ms)",
                        "metadata": {
                            "service": "api-gateway",
                            "endpoint": "/api/v1/process",
                            "latency_p95_ms": 1200,
                            "threshold_ms": 500
                        },
                        "metrics": {
                            "endpoint_latency_seconds": {
                                "count": 12450,
                                "sum": 9876.5,
                                "bucket": {
                                    "le_0.1": 4500,
                                    "le_0.5": 8900,
                                    "le_1.0": 11000,
                                    "le_2.5": 12400,
                                    "le_5.0": 12450,
                                    "le_+Inf": 12450
                                }
                            }
                        }
                    }
                ])
            ]
        
        elif self.system_type == MonitoringSystemType.DATADOG:
            return [
                {
                    "id": f"dd-{i}",
                    "name": scenario["name"],
                    "status": "firing",
                    "severity": scenario["severity"],
                    "description": scenario["description"],
                    "timestamp": now - timedelta(minutes=i*5, seconds=15),
                    "metadata": scenario.get("metadata", {}),
                    "metrics": scenario.get("metrics", {})
                }
                for i, scenario in enumerate([
                    {
                        "name": "Database Connection Pool Saturation",
                        "severity": "critical",
                        "description": "PostgreSQL connection pool is 98% full",
                        "metadata": {
                            "host": "db-prod-1a",
                            "database": "orders_db",
                            "connection_pool_used": 98,
                            "connection_pool_max": 100,
                            "waiting_queries": 47
                        },
                        "metrics": {
                            "postgresql.connections": {
                                "active": 98,
                                "idle": 2,
                                "waiting": 47,
                                "max": 100
                            },
                            "postgresql.queries": {
                                "active": 87,
                                "waiting": 47,
                                "long_running": 12
                            }
                        }
                    },
                    {
                        "name": "High Database Query Latency",
                        "severity": "warning",
                        "description": "Slow queries detected: 15 queries > 2s in the last 5 minutes",
                        "metadata": {
                            "host": "db-prod-1a",
                            "database": "orders_db",
                            "slow_query_count": 15,
                            "slow_query_threshold_ms": 2000,
                            "slowest_query_ms": 4500
                        },
                        "metrics": {
                            "postgresql.query_duration": {
                                "p50_ms": 120,
                                "p95_ms": 1850,
                                "p99_ms": 3200,
                                "max_ms": 4500
                            },
                            "postgresql.tuples": {
                                "returned_per_sec": 12500,
                                "fetched_per_sec": 9800,
                                "inserted_per_sec": 450,
                                "updated_per_sec": 320,
                                "deleted_per_sec": 45
                            }
                        }
                    }
                ])
            ]
        
        return []
    
    async def get_alerts(self) -> List[Dict]:
        """Get alerts from this monitoring system"""
        return self.alert_scenarios
    
    async def get_metrics(self, query: str, start_time: datetime, end_time: datetime) -> Dict:
        """Get metrics for the given query and time range"""
        # In a real implementation, this would query the monitoring system's API
        # For this demo, we'll return the metrics from our alert scenarios
        for alert in self.alert_scenarios:
            if alert.get("metrics"):
                return alert["metrics"]
        return {}

async def main():
    # Check for API key
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("❌ Error: ANTHROPIC_API_KEY environment variable not set")
        print("Please set your Anthropic API key and try again")
        print("You can get an API key at https://console.anthropic.com/settings/keys")
        return
    
    print("🚀 Starting Claude-Powered Incident Analysis Demo")
    print("=" * 60)
    print("This demo will:")
    print("1. Simulate alerts from multiple monitoring systems")
    print("2. Use Claude API to analyze the alerts")
    print("3. Provide a detailed root cause analysis")
    print("\nNote: This requires a valid ANTHROPIC_API_KEY environment variable\n")
    
    # Initialize the Claude analyzer
    claude = ClaudeAnalyzer(model="claude-3-haiku-20240307")  # Using Haiku for faster response
    
    # Create and configure the MCP server with mock systems
    print("\n🔧 Initializing monitoring systems...")
    mcp_server = MCPServer()
    
    # Add mock monitoring systems with realistic alert scenarios
    mcp_server.systems[MonitoringSystemType.GRAFANA] = RealisticMonitoringSystem(MonitoringSystemType.GRAFANA)
    mcp_server.systems[MonitoringSystemType.PROMETHEUS] = RealisticMonitoringSystem(MonitoringSystemType.PROMETHEUS)
    mcp_server.systems[MonitoringSystemType.DATADOG] = RealisticMonitoringSystem(MonitoringSystemType.DATADOG)
    
    # Connect to all systems
    print("\n🔌 Connecting to monitoring systems...")
    await mcp_server.connect()
    
    # Get all alerts
    print("\n🔍 Collecting alerts from all systems...")
    all_alerts = []
    for system_type, system in mcp_server.systems.items():
        try:
            alerts = await system.get_alerts()
            all_alerts.extend([
                Alert(
                    id=alert["id"],
                    name=alert["name"],
                    status=alert["status"],
                    severity=alert["severity"],
                    description=alert["description"],
                    timestamp=alert["timestamp"],
                    source=system_type,
                    metadata=alert.get("metadata", {})
                )
                for alert in alerts
            ])
            print(f"   • {system_type}: {len(alerts)} alerts")
        except Exception as e:
            print(f"   • {system_type}: Error - {str(e)}")
    
    if not all_alerts:
        print("\n❌ No alerts found to analyze")
        return
    
    print(f"\n📊 Total alerts collected: {len(all_alerts)}")
    
    # Group alerts by host/service for analysis
    alerts_by_host = {}
    for alert in all_alerts:
        host = alert.metadata.get("host") or alert.metadata.get("service") or "unknown"
        if host not in alerts_by_host:
            alerts_by_host[host] = []
        alerts_by_host[host].append(alert)
    
    print(f"\n🔍 Analyzing {len(alerts_by_host)} potential incidents...")
    
    # Analyze each group of alerts
    for host, alerts in alerts_by_host.items():
        print(f"\n📡 Analyzing incident for {host} ({len(alerts)} alerts)")
        print("-" * 60)
        
        # Get related metrics for these alerts
        metrics = {}
        for alert in alerts:
            alert_metrics = await mcp_server.systems[alert.source].get_metrics(
                query=f"{{host=\"{host}\"}}",
                start_time=alert.timestamp - timedelta(minutes=5),
                end_time=alert.timestamp
            )
            if alert_metrics:
                metrics.update(alert_metrics)
        
        # Convert alerts to dict for Claude
        alert_dicts = [
            {
                "source": alert.source.value,
                "name": alert.name,
                "severity": alert.severity,
                "status": alert.status,
                "description": alert.description,
                "timestamp": alert.timestamp.isoformat(),
                "metadata": alert.metadata
            }
            for alert in alerts
        ]
        
        # Get analysis from Claude
        print("🤖 Consulting Claude for analysis...")
        analysis = await claude.analyze_incident(alert_dicts, metrics)
        
        # Display the results
        if "error" in analysis:
            print(f"❌ Error: {analysis.get('message', 'Unknown error')}")
            continue
        
        print("\n📋 Incident Summary:")
        print(f"   {analysis.get('summary', 'No summary available')}")
        
        print("\n🎯 Root Cause:")
        print(f"   {analysis.get('root_cause', 'Could not determine root cause')}")
        
        if analysis.get('evidence'):
            print("\n🔍 Supporting Evidence:")
            for evidence in analysis['evidence']:
                print(f"   • {evidence}")
        
        if analysis.get('immediate_actions'):
            print("\n🚀 Recommended Immediate Actions:")
            for i, action in enumerate(analysis['immediate_actions'], 1):
                print(f"   {i}. {action}")
        
        if analysis.get('long_term_remediation'):
            print("\n🛠️  Long-term Remediation:")
            for i, action in enumerate(analysis['long_term_remediation'], 1):
                print(f"   {i}. {action}")
        
        print("\n" + "-" * 60)
    
    # Clean up
    print("\n🧹 Disconnecting from monitoring systems...")
    await mcp_server.disconnect()
    print("✅ Demo complete!")

if __name__ == "__main__":
    asyncio.run(main())
