#!/usr/bin/env python3
"""
Integration test script for MCP Server with real monitoring systems.

This script tests the MCP server against real instances of Grafana, Prometheus, and Datadog.
It requires the following environment variables to be set:

For Grafana:
- GRAFANA_URL: Base URL of the Grafana instance
- GRAFANA_API_KEY: API key with admin permissions

For Prometheus:
- PROMETHEUS_URL: Base URL of the Prometheus server

For Datadog:
- DATADOG_API_KEY: Datadog API key
- DATADOG_APP_KEY: Datadog application key
"""
import os
import asyncio
import json
from datetime import datetime, timedelta
import logging
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables from .env file if it exists
load_dotenv()

async def test_mcp_server():
    """Test the MCP server with real monitoring systems"""
    from mcp_server import MCPServer, MonitoringSystemType
    
    # Get configuration from environment variables
    config = {
        "monitoring_systems": []
    }
    
    # Add Grafana if configured
    if os.getenv("GRAFANA_URL") and os.getenv("GRAFANA_API_KEY"):
        config["monitoring_systems"].append({
            "type": "grafana",
            "url": os.getenv("GRAFANA_URL"),
            "api_key": os.getenv("GRAFANA_API_KEY")
        })
    
    # Add Prometheus if configured
    if os.getenv("PROMETHEUS_URL"):
        config["monitoring_systems"].append({
            "type": "prometheus",
            "url": os.getenv("PROMETHEUS_URL")
        })
    
    # Add Datadog if configured
    if os.getenv("DATADOG_API_KEY") and os.getenv("DATADOG_APP_KEY"):
        config["monitoring_systems"].append({
            "type": "datadog",
            "api_key": os.getenv("DATADOG_API_KEY"),
            "app_key": os.getenv("DATADOG_APP_KEY")
        })
    
    if not config["monitoring_systems"]:
        logger.error("No monitoring systems configured. Please set the required environment variables.")
        return
    
    logger.info("Starting MCP Server integration test...")
    logger.info(f"Connecting to {len(config['monitoring_systems'])} monitoring systems")
    
    # Create and start the MCP server
    server = MCPServer(config)
    
    try:
        # Connect to all configured systems
        connected = await server.connect()
        if not connected:
            logger.error("Failed to connect to one or more monitoring systems")
            return
        
        logger.info("Successfully connected to all monitoring systems")
        
        # Get alerts from all systems
        logger.info("\n=== Retrieving Alerts ===")
        alerts_by_system = await server.get_all_alerts()
        
        for system_type, alerts in alerts_by_system.items():
            logger.info(f"\n{system_type.upper()} - Found {len(alerts)} alerts:")
            for alert in alerts[:3]:  # Show first 3 alerts for brevity
                logger.info(f"  - {alert.name} ({alert.status}): {alert.description}")
            if len(alerts) > 3:
                logger.info(f"  ... and {len(alerts) - 3} more alerts")
        
        # Get metrics from all systems
        logger.info("\n=== Retrieving Metrics ===")
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=1)
        
        # Example queries for each system
        metric_queries = {
            MonitoringSystemType.GRAFANA: "sum(rate(container_cpu_usage_seconds_total[5m])) by (container_name) * 100",
            MonitoringSystemType.PROMETHEUS: "sum(rate(container_cpu_usage_seconds_total[5m])) by (container_name) * 100",
            MonitoringSystemType.DATADOG: "avg:system.cpu.user{*}"
        }
        
        for system_type in server.systems.keys():
            if system_type in metric_queries:
                try:
                    logger.info(f"\n{system_type.upper()} - Query: {metric_queries[system_type]}")
                    metrics = await server.systems[system_type].get_metrics(
                        metric_queries[system_type],
                        start_time,
                        end_time
                    )
                    
                    if metrics:
                        # Group metrics by name for better readability
                        metrics_by_name = {}
                        for metric in metrics:
                            if metric.name not in metrics_by_name:
                                metrics_by_name[metric.name] = []
                            metrics_by_name[metric.name].append(metric)
                        
                        # Log summary of metrics
                        for name, metric_list in metrics_by_name.items():
                            values = [m.value for m in metric_list]
                            logger.info(f"  - {name}: {len(metric_list)} data points")
                            if values:
                                logger.info(f"    Min: {min(values):.2f}, "
                                          f"Max: {max(values):.2f}, "
                                          f"Avg: {sum(values)/len(values):.2f}")
                    else:
                        logger.info("  No metrics returned")
                        
                except Exception as e:
                    logger.error(f"Error getting metrics from {system_type}: {str(e)}")
        
        # Test alert resolution if we have alerts
        logger.info("\n=== Testing Alert Resolution ===")
        for system_type, alerts in alerts_by_system.items():
            if alerts:
                test_alert = alerts[0]
                logger.info(f"Resolving alert in {system_type}: {test_alert.name}")
                try:
                    success = await server.resolve_alert(
                        system_type,
                        test_alert.id,
                        "Resolved by MCP Server integration test"
                    )
                    logger.info(f"  {'Success' if success else 'Failed'} to resolve alert")
                except Exception as e:
                    logger.error(f"  Error resolving alert: {str(e)}")
        
    except Exception as e:
        logger.error(f"Error during integration test: {str(e)}", exc_info=True)
    finally:
        # Clean up
        await server.disconnect()
        logger.info("\n=== Integration test completed ===")

if __name__ == "__main__":
    asyncio.run(test_mcp_server())
