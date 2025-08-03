"""
Advanced LLM Analysis Demo

This script demonstrates the enhanced LLM capabilities for alert analysis,
including dynamic analysis, multi-step reasoning, and interactive features.
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any

from llm_alert_detector.llm_integration import LLMIntegration
from llm_alert_detector.models import Alert, AlertSeverity
from llm_alert_detector.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def generate_sample_alert() -> Alert:
    """Generate a sample alert for demonstration"""
    return Alert(
        id="alert-12345",
        name="High CPU Usage",
        status="firing",
        severity=AlertSeverity.WARNING,
        description="CPU usage is above 90% for the last 15 minutes",
        timestamp=datetime.utcnow(),
        source="prometheus",
        metadata={
            "instance": "webserver-01",
            "job": "node_exporter",
            "severity": "warning",
            "summary": "High CPU usage on webserver-01",
            "metrics": {
                "cpu_usage_percent": 92.5,
                "load_average_1m": 4.2,
                "load_average_5m": 3.8,
                "load_average_15m": 2.9
            },
            "annotations": {
                "description": "CPU usage is high on webserver-01",
                "runbook_url": "https://example.com/runbooks/high-cpu"
            }
        }
    )

def generate_historical_metrics() -> List[Dict[str, Any]]:
    """Generate sample historical metrics"""
    now = datetime.utcnow()
    metrics = []
    
    # Generate 24 hours of data
    for hours_ago in range(24, 0, -1):
        timestamp = now - timedelta(hours=hours_ago)
        # Simulate normal usage with some variation
        base_usage = 30 + (10 * (hours_ago % 3))  # Varies between 30-50%
        # Add some noise
        noise = (hash(str(timestamp)) % 20) - 10  # Random value between -10 and 10
        cpu_usage = max(0, min(100, base_usage + noise))
        
        metrics.append({
            "timestamp": timestamp.isoformat(),
            "metric": "cpu_usage_percent",
            "value": cpu_usage,
            "instance": "webserver-01"
        })
    
    # Add a recent spike
    for minutes_ago in range(60, 0, -5):
        timestamp = now - timedelta(minutes=minutes_ago)
        # Simulate increasing CPU usage
        cpu_usage = 70 + (minutes_ago * 0.5)  # Ramp up to 100%
        
        metrics.append({
            "timestamp": timestamp.isoformat(),
            "metric": "cpu_usage_percent",
            "value": min(100, cpu_usage),
            "instance": "webserver-01"
        })
    
    return metrics

async def demo_advanced_analysis():
    """Demonstrate advanced LLM analysis features"""
    logger.info("Starting advanced LLM analysis demo...")
    
    # Initialize the LLM integration
    llm = LLMIntegration()
    
    # Generate sample data
    alert = await generate_sample_alert()
    historical_metrics = generate_historical_metrics()
    
    logger.info("\n=== Sample Alert ===")
    print(json.dumps(alert.dict(), indent=2, default=str))
    
    # 1. Basic alert analysis
    logger.info("\n=== Basic Alert Analysis ===")
    analysis = await llm.analyze_alert(alert, {
        "historical_metrics": historical_metrics[-24:],  # Last 24 data points
        "system_state": {
            "webserver-01": {
                "status": "online",
                "last_restart": (datetime.utcnow() - timedelta(days=7)).isoformat(),
                "version": "1.2.3"
            }
        }
    })
    print("\nAnalysis Results:")
    print(json.dumps(analysis, indent=2))
    
    # 2. Interactive analysis
    logger.info("\n=== Interactive Analysis ===")
    session_id = await llm.start_interactive_session(alert)
    
    # Initial analysis
    response = await llm.process_interaction(
        session_id, 
        "Please analyze this alert and suggest potential causes."
    )
    print("\nAI Response:")
    print(response)
    
    # Follow-up question
    response = await llm.process_interaction(
        session_id,
        "What are the immediate actions I should take?"
    )
    print("\nAI Response:")
    print(response)
    
    # 3. Generate remediation playbook
    logger.info("\n=== Remediation Playbook ===")
    playbook = await llm.generate_remediation_playbook(alert, {
        "historical_metrics": historical_metrics
    })
    print("\nRemediation Playbook:")
    print(json.dumps(playbook, indent=2))
    
    # 4. Metric anomaly detection
    logger.info("\n=== Metric Anomaly Detection ===")
    anomaly_analysis = await llm.analyze_metric_anomalies(
        historical_metrics,
        alert
    )
    print("\nAnomaly Analysis:")
    print(json.dumps(anomaly_analysis, indent=2))
    
    # 5. Event correlation
    logger.info("\n=== Event Correlation ===")
    events = [
        {
            "timestamp": (datetime.utcnow() - timedelta(minutes=30)).isoformat(),
            "type": "deployment",
            "service": "api-service",
            "version": "1.3.0"
        },
        {
            "timestamp": (datetime.utcnow() - timedelta(minutes=25)).isoformat(),
            "type": "config_change",
            "service": "api-service",
            "change": "Increased worker threads from 4 to 8"
        },
        {
            "timestamp": (datetime.utcnow() - timedelta(minutes=20)).isoformat(),
            "type": "alert",
            "name": "High CPU Usage",
            "severity": "warning",
            "instance": "webserver-01"
        }
    ]
    
    correlation = await llm.correlate_events(events)
    print("\nEvent Correlation:")
    print(json.dumps(correlation, indent=2))
    
    # 6. Generate incident report
    logger.info("\n=== Incident Report ===")
    report = await llm.generate_incident_report(alert, analysis)
    print("\nIncident Report:")
    print(report)
    
    logger.info("\n=== Demo Complete ===")

if __name__ == "__main__":
    asyncio.run(demo_advanced_analysis())
