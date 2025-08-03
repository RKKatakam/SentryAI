"""
Demo script for MockPrometheusClient

This script demonstrates how to use the MockPrometheusClient to generate and query
mock monitoring data without requiring a real Prometheus server.
"""
import asyncio
import json
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import pandas as pd
from llm_alert_detector.mock_prometheus_client import MockPrometheusClient

async def demo_instant_queries(client):
    """Demonstrate instant queries."""
    print("\n=== Instant Queries ===")
    
    # Simple metric query
    print("\n1. Simple metric query:")
    result = await client.query("http_requests_total")
    print(f"Query result: {json.dumps(result, indent=2)}\n")
    
    # Rate query
    print("2. Rate query:")
    result = await client.query("rate(http_requests_total[5m])")
    print(f"Rate query result: {json.dumps(result, indent=2)}\n")
    
    # Aggregation query
    print("3. Aggregation query:")
    result = await client.query("sum(rate(http_requests_total[5m])) by (status)")
    print(f"Aggregation result: {json.dumps(result, indent=2)}")

async def demo_range_queries(client):
    """Demonstrate range queries with visualization."""
    print("\n=== Range Queries ===")
    
    # Set up time range (last hour)
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=1)
    
    # Execute range query
    print("Executing range query for http_requests_total...")
    result = await client.query_range(
        "http_requests_total",
        start_time=start_time,
        end_time=end_time,
        step="1m"
    )
    
    # Process and visualize results
    if result['status'] == 'success':
        print(f"Retrieved {len(result['data']['result'])} time series")
        
        # Convert to pandas DataFrame for easier manipulation
        for series in result['data']['result'][:3]:  # Show first 3 series
            df = pd.DataFrame(series['values'], columns=['timestamp', 'value'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
            df['value'] = pd.to_numeric(df['value'])
            
            # Plot the time series
            plt.figure(figsize=(12, 4))
            plt.plot(df['timestamp'], df['value'], label=str(series['metric']))
            plt.title(f"Time Series: {series['metric']}")
            plt.xlabel('Time')
            plt.ylabel('Value')
            plt.xticks(rotation=45)
            plt.legend()
            plt.tight_layout()
            
            # Save the plot
            filename = f"timeseries_{str(series['metric']).replace(' ', '_')[:30]}.png"
            plt.savefig(filename)
            print(f"Saved plot to {filename}")
            plt.close()
    else:
        print(f"Error: {result.get('error', 'Unknown error')}")

async def demo_alerts(client):
    """Demonstrate alert queries."""
    print("\n=== Alerts ===")
    
    # Get active alerts
    print("Active alerts:")
    alerts = await client.get_alerts()
    
    if alerts['status'] == 'success':
        for alert in alerts['data']['alerts']:
            print(f"\n- {alert['labels']['alertname']} ({alert['labels']['severity']}):")
            print(f"  {alert['annotations']['description']}")
            print(f"  State: {alert['state']} since {alert['activeAt']}")
    else:
        print(f"Error: {alerts.get('error', 'Unknown error')}")

async def demo_metadata(client):
    """Demonstrate metadata queries."""
    print("\n=== Metric Metadata ===")
    
    # List all available metrics
    metadata = await client.get_metric_metadata()
    print(f"Available metrics: {', '.join(metadata.keys())}")
    
    # Show details for a specific metric
    metric_name = "http_requests_total"
    print(f"\nDetails for {metric_name}:")
    print(json.dumps(metadata[metric_name], indent=2))

async def main():
    """Run all demos."""
    print("Starting Mock Prometheus Client Demo")
    print("=" * 40)
    
    # Initialize client
    client = MockPrometheusClient()
    
    try:
        await demo_instant_queries(client)
        await demo_range_queries(client)
        await demo_alerts(client)
        await demo_metadata(client)
        
        print("\nDemo completed successfully!")
        print("Check the generated .png files for time series visualizations.")
        
    except Exception as e:
        print(f"Error during demo: {e}")

if __name__ == "__main__":
    asyncio.run(main())
