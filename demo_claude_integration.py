"""
Claude API Integration Demo with Mock Monitoring

This script demonstrates how to use the LLM integration with Anthropic's Claude API
to analyze alerts and metrics from mock monitoring systems.
"""
import asyncio
import json
import logging
import matplotlib.pyplot as plt
import pandas as pd
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional, Tuple
import os
import random

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the project root to the Python path
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.absolute()))

from llm_alert_detector.llm_integration import LLMIntegration
from llm_alert_detector.models import Alert, AlertSeverity, MonitoringSystemType
from llm_alert_detector.config import LLMProviderType
from llm_alert_detector.mock_prometheus_client import MockPrometheusClient
from llm_alert_detector.mock_grafana_client import MockGrafanaClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def generate_sample_alert() -> Alert:
    """Generate a sample alert for demonstration"""
    return Alert(
        id=f"alert-{random.randint(1000, 9999)}",
        name=random.choice([
            "High Memory Usage", 
            "High CPU Load", 
            "High Error Rate",
            "High Latency",
            "Service Degradation"
        ]),
        status="firing",
        severity=random.choice([
            AlertSeverity.WARNING, 
            AlertSeverity.CRITICAL, 
            AlertSeverity.ERROR
        ]),
        description=random.choice([
            "Memory usage is above 85% for the last 15 minutes",
            "CPU load is above 80% for the last 10 minutes",
            "Error rate has increased by 200% in the last 5 minutes",
            "P99 latency has increased to 2.5s (threshold: 1s)",
            "Service response time is degraded"
        ]),
        timestamp=datetime.now(timezone.utc).replace(microsecond=0),
        source=random.choice(list(MonitoringSystemType)),
        metadata={
            "instance": f"app-server-{random.randint(1, 10):02d}",
            "job": random.choice(["node_exporter", "app-metrics", "api-service"]),
            "severity": random.choice(["warning", "critical"]),
            "summary": "High resource usage detected",
            "metrics": {
                "cpu_usage_percent": round(random.uniform(50, 95), 1),
                "memory_usage_percent": round(random.uniform(60, 98), 1),
                "memory_available_gb": round(random.uniform(0.5, 4.0), 1),
                "request_latency_ms": round(random.uniform(100, 2000)),
                "error_rate": round(random.uniform(0.1, 10.0), 2)
            },
            "annotations": {
                "description": "Resource usage has exceeded thresholds",
                "runbook_url": "https://example.com/runbooks/resource-usage",
                "dashboard_url": "https://grafana.example.com/d/abc123"
            }
        }
    )

async def setup_mock_monitoring() -> Tuple[MockPrometheusClient, MockGrafanaClient]:
    """Set up mock monitoring clients"""
    logger.info("Setting up mock monitoring systems...")
    
    # Initialize mock clients
    prometheus = MockPrometheusClient()
    grafana = MockGrafanaClient()
    
    logger.info("Mock monitoring systems ready")
    return prometheus, grafana

async def collect_metrics(prometheus: MockPrometheusClient, alert: Alert) -> Dict[str, Any]:
    """Collect relevant metrics based on the alert"""
    logger.info("\n=== Collecting Metrics ===")
    
    # Determine which metrics to collect based on alert type
    metrics = {}
    
    if "memory" in alert.name.lower():
        # Get memory metrics
        result = await prometheus.query_range(
            "node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes",
            start_time=datetime.utcnow() - timedelta(hours=1),
            end_time=datetime.utcnow(),
            step="1m"
        )
        metrics["memory_usage"] = result
        
    if "cpu" in alert.name.lower():
        # Get CPU metrics
        result = await prometheus.query_range(
            '100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[5m]))) * 100',
            start_time=datetime.utcnow() - timedelta(hours=1),
            end_time=datetime.utcnow(),
            step="1m"
        )
        metrics["cpu_usage"] = result
    
    if "error" in alert.name.lower() or "latency" in alert.name.lower():
        # Get HTTP metrics
        result = await prometheus.query_range(
            "rate(http_requests_total[5m])",
            start_time=datetime.utcnow() - timedelta(hours=1),
            end_time=datetime.utcnow(),
            step="1m"
        )
        metrics["http_requests"] = result
    
    logger.info(f"Collected {len(metrics)} metric sets")
    return metrics

async def visualize_metrics(metrics: Dict[str, Any]):
    """Generate visualizations for the collected metrics"""
    logger.info("\n=== Generating Visualizations ===")
    
    for metric_name, data in metrics.items():
        if data['status'] != 'success':
            continue
            
        for series in data['data']['result']:
            # Convert to DataFrame for easier manipulation
            df = pd.DataFrame(series['values'], columns=['timestamp', 'value'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
            df['value'] = pd.to_numeric(df['value'])
            
            # Create plot
            plt.figure(figsize=(12, 4))
            plt.plot(df['timestamp'], df['value'])
            plt.title(f"{metric_name} - {series.get('metric', {}).get('instance', '')}")
            plt.xlabel('Time')
            plt.ylabel('Value')
            plt.xticks(rotation=45)
            plt.tight_layout()
            
            # Save the plot
            filename = f"{metric_name}_{series.get('metric', {}).get('instance', 'all')}.png".replace(':', '_')
            plt.savefig(filename)
            plt.close()
            logger.info(f"Saved visualization: {filename}")

async def demo_claude_analysis():
    """Demonstrate Claude API integration with mock monitoring"""
    logger.info("Starting Claude API integration demo with mock monitoring...")
    
    # Check if Anthropic API key is set
    if not os.getenv("ANTHROPIC_API_KEY"):
        logger.error("ANTHROPIC_API_KEY environment variable not set")
        logger.info("Please set ANTHROPIC_API_KEY in your .env file or environment variables")
        return
    
    try:
        # Initialize mock monitoring
        prometheus, grafana = await setup_mock_monitoring()
        
        # Initialize Claude client
        model_name = os.getenv("LLM_MODEL", "claude-3-opus-20240229")
        llm = LLMIntegration(
            model_name=model_name,
            provider=LLMProviderType.CLAUDE,
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2000"))
        )
        
        # Generate a sample alert
        alert = await generate_sample_alert()
        logger.info(f"\n=== Generated Alert ===\n{json.dumps(alert.to_dict(), indent=2, default=str)}")
        
        # Collect relevant metrics
        metrics = await collect_metrics(prometheus, alert)
        
        # Generate visualizations
        await visualize_metrics(metrics)
        
        # Start an interactive session with Claude
        logger.info("\n=== Starting Interactive Session with Claude ===")
        session_id = await llm.start_interactive_session(alert)
        
        # Provide context about the metrics
        context = {
            "monitoring_system": alert.source.value,
            "metrics_collected": list(metrics.keys()),
            "visualizations_available": [f"{k}.png" for k in metrics.keys()]
        }
        
        # First interaction - analyze the alert with metrics
        logger.info("\nAsking Claude to analyze the alert with metrics...")
        response = await llm.process_interaction(
            session_id,
            f"""Please analyze this alert and the associated metrics I've collected.
            
            Alert details:
            {json.dumps(alert.to_dict(), indent=2, default=str)}
            
            Metrics collected: {', '.join(metrics.keys())}
            
            Please provide:
            1. Potential root causes
            2. Immediate actions to take
            3. Any additional metrics that would be helpful"""
        )
        logger.info("\nClaude's Analysis:")
        print(response)
        
        # Generate a remediation playbook
        logger.info("\n=== Generating Remediation Playbook ===")
        playbook = await llm.generate_remediation_playbook(alert, {
            "context": "This is a production environment with the following metrics available: " + 
                      ", ".join(metrics.keys()),
            "environment": {
                "system": "Linux",
                "monitoring_tools": ["Prometheus", "Grafana"],
                "has_access_to_system": True
            }
        })
        
        logger.info("\nGenerated Playbook:")
        print(json.dumps(playbook, indent=2))
        
        logger.info("\n=== Demo Complete ===")
        logger.info("Check the generated .png files for metric visualizations")
        
    except Exception as e:
        logger.error(f"Error during demo: {str(e)}", exc_info=True)

if __name__ == "__main__":
    asyncio.run(demo_claude_analysis())
