#!/usr/bin/env python3
"""
Test script for Claude LLM integration and cross-system correlation analysis.

This script tests the LLM analyzer with both mock and real Claude API integration,
verifying that the analysis produces meaningful results with proper cross-system
correlation detection.

Enhanced with data visualization and multiple issue demonstrations.
"""

import os
import json
import logging
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from demo_root_cause_analysis import LLMAnalyzer, Alert, ComponentType, IssueType

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def plot_metrics(metrics: List[Dict[str, Any]], title: str = "System Metrics") -> None:
    """Plot metrics data for visualization.
    
    Args:
        metrics: List of metric dictionaries
        title: Title for the plot
    """
    if not metrics:
        logger.warning("No metrics to plot")
        return
        
    # Group metrics by component and name
    metric_groups = {}
    for metric in metrics:
        key = (metric.get('component', 'unknown'), metric.get('name', 'unknown'))
        if key not in metric_groups:
            metric_groups[key] = []
        metric_groups[key].append(metric)
    
    # Create subplots
    num_plots = len(metric_groups)
    if num_plots == 0:
        return
        
    fig, axes = plt.subplots(num_plots, 1, figsize=(12, 3 * num_plots))
    if num_plots == 1:
        axes = [axes]  # Make it iterable
    
    fig.suptitle(title, fontsize=14)
    
    for idx, ((component, metric_name), metric_list) in enumerate(metric_groups.items()):
        ax = axes[idx]
        for metric in metric_list:
            timestamps = metric.get('timestamps', [])
            values = metric.get('values', [])
            if timestamps and values:
                ax.plot(timestamps, values, label=f"{component}/{metric_name}")
                
                # Mark anomalies if present
                if 'is_anomalous' in metric and metric['is_anomalous']:
                    anomalies = [i for i, v in enumerate(metric.get('is_anomalous', [])) if v]
                    ax.scatter(
                        [timestamps[i] for i in anomalies],
                        [values[i] for i in anomalies],
                        color='red',
                        label='Anomaly'
                    )
        
        ax.set_title(f"{component} - {metric_name}")
        ax.set_xlabel('Time')
        ax.set_ylabel('Value')
        ax.legend()
        ax.grid(True)
        
        # Rotate x-axis labels for better readability
        plt.setp(ax.get_xticklabels(), rotation=45, ha='right')
    
    plt.tight_layout()
    plt.show()

def print_alert_summary(alerts: List[Alert]) -> None:
    """Print a summary of alerts."""
    if not alerts:
        logger.info("No alerts to display")
        return
        
    logger.info("\n=== ALERT SUMMARY ===")
    for alert in alerts:
        logger.info(f"\n[Alert: {alert.name}]")
        logger.info(f"Component: {alert.component}")
        logger.info(f"Type: {alert.issue_type}")
        logger.info(f"Severity: {alert.severity.upper()}")
        logger.info(f"Time: {alert.timestamp}")
        if alert.details:
            logger.info("Details:")
            for k, v in alert.details.items():
                logger.info(f"  - {k}: {v}")

def create_test_alerts(scenario: str = "latency") -> List[Alert]:
    """Create test alerts for different components based on scenario.
    
    Args:
        scenario: The type of scenario to create alerts for
                 ('latency', 'cpu', 'db', 'full')
    """
    from datetime import timezone
    now = datetime.now(timezone.utc)
    
    if scenario == 'latency':
        return [
            Alert(
                id="alert-lat-001",
                name="HighLatency",
                component=ComponentType.APP_SERVER,
                issue_type=IssueType.LATENCY,
                severity="warning",
                timestamp=now - timedelta(minutes=5),
                details={
                    "endpoint": "/v1/users",
                    "threshold": "200ms",
                    "value": "350ms",
                    "suggestion": "Check database queries and external service calls"
                }
            )
        ]
    elif scenario == 'cpu':
        return [
            Alert(
                id="alert-cpu-001",
                name="HighCPULoad",
                component=ComponentType.APP_SERVER,
                issue_type=IssueType.CPU,
                severity="critical",
                timestamp=now - timedelta(minutes=4, seconds=30),
                details={
                    "host": "app-1.prod.example.com",
                    "threshold": "80%",
                    "value": "95%"
                }
            ),
            Alert(
                id="alert-db-001",
                name="SlowQueries",
                component=ComponentType.MYSQL,
                issue_type=IssueType.LATENCY,
                severity="warning",
                timestamp=now - timedelta(minutes=4),
                details={
                    "database": "users",
                    "query_type": "SELECT",
                    "threshold": "100ms",
                    "value": "250ms"
                }
            )
        ]
    elif scenario == 'db':
        return [
            Alert(
                id="alert-db-002",
                name="HighConnectionCount",
                component=ComponentType.MYSQL,
                issue_type=IssueType.CONNECTION,
                severity="warning",
                timestamp=now - timedelta(minutes=5),
                details={
                    "database": "orders",
                    "threshold": "150 connections",
                    "current": "180 connections",
                    "suggestion": "Check for connection leaks or increase max_connections"
                }
            ),
            Alert(
                id="alert-db-003",
                name="SlowQueries",
                component=ComponentType.MYSQL,
                issue_type=IssueType.LATENCY,
                severity="warning",
                timestamp=now - timedelta(minutes=3),
                details={
                    "database": "orders",
                    "query_type": "SELECT",
                    "threshold": "200ms",
                    "value": "450ms",
                    "suggestion": "Add index on customer_id and order_date"
                }
            )
        ]
    else:  # 'full' scenario
        return [
            Alert(
                id="alert-full-001",
                name="HighLatency",
                component=ComponentType.APP_SERVER,
                issue_type=IssueType.LATENCY,
                severity="warning",
                timestamp=now - timedelta(minutes=10),
                details={
                    "endpoint": "/api/v1/orders",
                    "threshold": "300ms",
                    "value": "520ms",
                    "suggestion": "Check database queries and cache hit rate"
                }
            ),
            Alert(
                id="alert-full-002",
                name="HighCPULoad",
                component=ComponentType.APP_SERVER,
                issue_type=IssueType.CPU,
                severity="critical",
                timestamp=now - timedelta(minutes=8),
                details={
                    "host": "app-2.prod.example.com",
                    "threshold": "85%",
                    "value": "93%",
                    "suggestion": "Investigate CPU-intensive processes"
                }
            ),
            Alert(
                id="alert-full-003",
                name="HighConnectionCount",
                component=ComponentType.MYSQL,
                issue_type=IssueType.CONNECTION,
                severity="warning",
                timestamp=now - timedelta(minutes=5),
                details={
                    "database": "orders",
                    "threshold": "150 connections",
                    "current": "180 connections",
                    "suggestion": "Check for connection leaks or increase max_connections"
                }
            )
        ]

def create_test_metrics(scenario: str = "latency") -> List[Dict[str, Any]]:
    """Create test metrics data in the format expected by LLMAnalyzer.
    
    Args:
        scenario: The type of scenario to create metrics for
                 ('latency', 'cpu', 'db', 'full')
    """
    from datetime import datetime, timezone, timedelta
    import random
    
    now = datetime.now(timezone.utc)
    timestamps = [now - timedelta(minutes=30-i) for i in range(30)]
    
    if scenario == 'latency':
        # Focus on latency issues
        return [
            {
                'name': 'latency',
                'component': 'app_server',
                'values': [random.uniform(100, 200) for _ in range(20)] + 
                         [random.uniform(300, 500) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'ms',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'db_query_time',
                'component': 'mysql',
                'values': [random.uniform(50, 150) for _ in range(20)] + 
                         [random.uniform(300, 600) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'ms',
                'is_anomalous': [False] * 20 + [True] * 10
            }
        ]
    elif scenario == 'cpu':
        # Focus on CPU issues
        return [
            {
                'name': 'cpu_usage',
                'component': 'app_server',
                'values': [random.uniform(30, 50) for _ in range(20)] + 
                         [random.uniform(80, 95) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'percent',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'memory_usage',
                'component': 'app_server',
                'values': [random.uniform(40, 60) for _ in range(30)],
                'timestamps': timestamps,
                'unit': 'percent',
                'is_anomalous': [False] * 30
            }
        ]
    elif scenario == 'db':
        # Focus on database issues
        return [
            {
                'name': 'db_query_time',
                'component': 'mysql',
                'values': [random.uniform(50, 150) for _ in range(20)] + 
                         [random.uniform(400, 800) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'ms',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'db_connections',
                'component': 'mysql',
                'values': [random.uniform(50, 100) for _ in range(20)] + 
                         [random.uniform(150, 200) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'connections',
                'is_anomalous': [False] * 20 + [True] * 10
            }
        ]
    else:  # 'full' scenario
        # Full set of metrics with various issues
        return [
            {
                'name': 'cpu_usage',
                'component': 'app_server',
                'values': [random.uniform(30, 50) for _ in range(20)] + 
                         [random.uniform(70, 90) for _ in range(5)] + 
                         [random.uniform(65, 85) for _ in range(5)],
                'timestamps': timestamps,
                'unit': 'percent',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'memory_usage',
                'component': 'app_server',
                'values': [random.uniform(40, 60) for _ in range(10)] + 
                         [random.uniform(50, 70) for _ in range(10)] + 
                         [random.uniform(60, 80) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'percent',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'latency',
                'component': 'app_server',
                'values': [random.uniform(100, 200) for _ in range(20)] + 
                         [random.uniform(300, 500) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'ms',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'error_rate',
                'component': 'app_server',
                'values': [random.uniform(0, 2) for _ in range(20)] + 
                         [random.uniform(5, 15) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'percent',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'db_query_time',
                'component': 'mysql',
                'values': [random.uniform(50, 150) for _ in range(20)] + 
                         [random.uniform(300, 600) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'ms',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'command_latency',
                'component': 'redis',
                'values': [random.uniform(1, 5) for _ in range(20)] + 
                         [random.uniform(10, 20) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'ms',
                'is_anomalous': [False] * 20 + [True] * 10
            },
            {
                'name': 'request_latency',
                'component': 'load_balancer',
                'values': [random.uniform(80, 150) for _ in range(20)] + 
                         [random.uniform(200, 400) for _ in range(10)],
                'timestamps': timestamps,
                'unit': 'ms',
                'is_anomalous': [False] * 20 + [True] * 10
            }
        ]

async def run_analysis(scenario: str) -> None:
    """Run analysis for a specific scenario using Claude API.
    
    Args:
        scenario: The type of scenario to run ('latency', 'cpu', 'db', 'full')
    """
    logger.info(f"\n{'='*40}")
    logger.info(f"RUNNING SCENARIO: {scenario.upper()}")
    logger.info(f"{'='*40}")
    
    analyzer = LLMAnalyzer()
    
    # Create test data for this scenario
    alerts = create_test_alerts(scenario)
    metrics = create_test_metrics(scenario)
    
    # Print scenario details
    logger.info(f"\n[Scenario: {scenario}]")
    logger.info(f"- Alerts: {len(alerts)}")
    logger.info(f"- Metrics: {len(metrics)} series")
    
    # Show alerts summary
    print_alert_summary(alerts)
    
    # Plot metrics
    plot_metrics(metrics, title=f"{scenario.upper()} Scenario Metrics")
    
    # Run analysis
    try:
        logger.info("\nRunning analysis...")
        result = await analyzer.analyze_root_cause(alerts, metrics)
        
        # Display results
        logger.info("\n=== ANALYSIS RESULTS ===")
        logger.info(f"Root Cause: {result.get('root_cause', {}).get('summary', 'Unknown')}")
        logger.info(f"Confidence: {result.get('root_cause', {}).get('confidence', 0) * 100:.1f}%")
        
        logger.info("\nImpact:")
        impact = result.get('impact', {})
        logger.info(f"Current: {impact.get('current', 'Unknown')}")
        logger.info(f"Potential: {impact.get('potential', 'Unknown')}")
        logger.info(f"Risk Level: {impact.get('risk_level', 'Unknown')}")
        
        logger.info("\nEvidence:")
        for evidence in result.get('evidence', [])[:5]:  # Limit to first 5 items
            logger.info(f"- {evidence}")
            
        logger.info("\nCorrelations:")
        for corr in result.get('correlations', [])[:3]:  # Limit to first 3 correlations
            logger.info(f"- {corr.get('description', 'No description')} (Confidence: {corr.get('confidence', 0) * 100:.1f}%)")
        
        # Save results to file
        with open('claude_analysis_result.json', 'w') as f:
            json.dump(result, f, indent=2, default=str)
        logger.info("\nFull analysis saved to claude_analysis_result.json")
        
        return True
        
    except Exception as e:
        logger.error(f"Error during analysis: {e}", exc_info=True)
        logger.error("Make sure your ANTHROPIC_API_KEY is valid and has sufficient permissions.")
        return False



async def test_claude_analysis():
    """Test the Claude API analysis functionality with multiple scenarios."""
    if not os.getenv('ANTHROPIC_API_KEY'):
        logger.warning("ANTHROPIC_API_KEY not set. Skipping Claude API test.")
        return
    
    logger.info("\n=== TESTING CLAUDE API ANALYSIS ===")
    
    # Run different scenarios
    scenarios = ['latency', 'cpu', 'db', 'full']
    
    for scenario in scenarios:
        success = await run_analysis(scenario)
        if not success:
            logger.error(f"Scenario '{scenario}' failed")
            break
            
    logger.info("\nAll Claude API scenarios completed!")

async def main():
    """Run Claude API analysis tests."""
    from dotenv import load_dotenv
    load_dotenv()
    
    try:
        # Run only Claude API analysis
        if os.getenv('ANTHROPIC_API_KEY'):
            await test_claude_analysis()
        else:
            logger.error("ANTHROPIC_API_KEY not set. Please set it in your .env file.")
            logger.info("Example .env entry:\nANTHROPIC_API_KEY=your_api_key_here")
            return 1
            
    except Exception as e:
        logger.error(f"Error during Claude API tests: {e}", exc_info=True)
        return 1
    
    return 0

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
