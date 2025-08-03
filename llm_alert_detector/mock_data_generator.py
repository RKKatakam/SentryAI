"""
Mock Data Generator

Generates realistic mock data for monitoring systems like Grafana, Prometheus, etc.
without requiring actual database connections.
"""
import random
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union
import numpy as np
from faker import Faker
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

class MockDataGenerator:
    """Generates mock monitoring data for testing and development."""
    
    def __init__(self, seed: Optional[int] = None):
        """Initialize the mock data generator."""
        self.fake = Faker()
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
            Faker.seed(seed)
    
    def generate_metrics(
        self, 
        metric_name: str, 
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        interval: int = 60,
        min_value: float = 0,
        max_value: float = 100,
        trend: str = 'stable',
        noise: float = 5.0,
        seasonal_pattern: Optional[Dict] = None,
        anomalies: Optional[List[Dict]] = None
    ) -> List[Dict]:
        """
        Generate time series metrics data.
        
        Args:
            metric_name: Name of the metric
            start_time: Start time for the data
            end_time: End time for the data
            interval: Time between data points in seconds
            min_value: Minimum value for the metric
            max_value: Maximum value for the metric
            trend: Trend type ('increasing', 'decreasing', 'stable')
            noise: Amount of random noise to add
            seasonal_pattern: Optional seasonal pattern configuration
            anomalies: List of anomaly configurations
            
        Returns:
            List of metric data points
        """
        # Set default time range (last 24 hours)
        end_time = end_time or datetime.utcnow()
        start_time = start_time or (end_time - timedelta(hours=24))
        
        # Generate timestamps
        timestamps = []
        current = start_time
        while current <= end_time:
            timestamps.append(current)
            current += timedelta(seconds=interval)
        
        # Generate base values based on trend
        if trend == 'increasing':
            base_values = np.linspace(min_value, max_value, len(timestamps))
        elif trend == 'decreasing':
            base_values = np.linspace(max_value, min_value, len(timestamps))
        else:  # stable
            avg = (min_value + max_value) / 2
            base_values = np.full(len(timestamps), avg)
        
        # Add seasonal patterns if specified
        if seasonal_pattern:
            period = seasonal_pattern.get('period', 24 * 3600)  # Default: daily
            amplitude = seasonal_pattern.get('amplitude', (max_value - min_value) * 0.3)
            
            # Convert period from seconds to data points
            points_in_period = period / interval
            x = np.linspace(0, 2 * np.pi * (len(timestamps) / points_in_period), len(timestamps))
            seasonal = np.sin(x) * amplitude
            base_values += seasonal
        
        # Add noise
        noise_values = np.random.normal(0, noise, len(timestamps))
        values = np.clip(base_values + noise_values, min_value, max_value)
        
        # Add anomalies if specified
        if anomalies:
            for anomaly in anomalies:
                if random.random() < anomaly.get('probability', 0.1):
                    idx = random.randint(0, len(timestamps) - 1)
                    anomaly_type = anomaly.get('type', 'spike')
                    
                    if anomaly_type == 'spike':
                        values[idx] = max_value * 1.5
                    elif anomaly_type == 'drop':
                        values[idx] = min_value * 0.5
                    elif anomaly_type == 'step':
                        values[idx:] += (max_value - min_value) * 0.5
        
        # Create result
        return [
            {
                'timestamp': ts.isoformat(),
                'metric': metric_name,
                'value': float(val),
                'tags': {}
            }
            for ts, val in zip(timestamps, values)
        ]
    
    def generate_prometheus_metrics(
        self,
        metric_name: str,
        label_config: Dict[str, List[str]],
        **kwargs
    ) -> List[Dict]:
        """
        Generate Prometheus-style metrics with labels.
        
        Args:
            metric_name: Name of the metric
            label_config: Dictionary of label names to possible values
            **kwargs: Additional arguments passed to generate_metrics
            
        Returns:
            List of metric data points with labels
        """
        # Generate all combinations of labels
        from itertools import product
        
        # Get all label combinations
        label_names = list(label_config.keys())
        label_values = list(product(*label_config.values()))
        
        all_metrics = []
        
        for values in label_values:
            # Create labels dictionary
            labels = dict(zip(label_names, values))
            
            # Generate metrics for this label combination
            metrics = self.generate_metrics(metric_name, **kwargs)
            
            # Add labels to each data point
            for point in metrics:
                point['labels'] = labels
                
            all_metrics.extend(metrics)
        
        return all_metrics
    
    def generate_grafana_dashboard(
        self,
        title: str = "Sample Dashboard",
        panels: int = 3,
        time_range: Dict[str, str] = None,
        refresh_intervals: List[str] = None
    ) -> Dict[str, Any]:
        """
        Generate a Grafana dashboard configuration.
        
        Args:
            title: Dashboard title
            panels: Number of panels to generate
            time_range: Time range for the dashboard
            refresh_intervals: List of refresh intervals
            
        Returns:
            Grafana dashboard configuration
        """
        time_range = time_range or {
            'from': 'now-24h',
            'to': 'now'
        }
        
        refresh_intervals = refresh_intervals or ['5s', '10s', '30s', '1m', '5m', '15m', '30m', '1h', '2h', '1d']
        
        # Generate panels
        panel_titles = [
            "CPU Usage", "Memory Usage", "Request Rate", 
            "Error Rate", "Response Time", "Queue Length"
        ]
        
        panel_objects = []
        num_panels = min(panels, len(panel_titles))
        for i in range(num_panels):
            panel = {
                'title': panel_titles[i],
                'type': 'graph',
                'gridPos': {
                    'x': (i % 2) * 12,
                    'y': (i // 2) * 8,
                    'w': 12,
                    'h': 8
                },
                'targets': [
                    {
                        'expr': f'mock_metric_{i}',
                        'refId': 'A',
                        'format': 'time_series'
                    }
                ]
            }
            panel_objects.append(panel)
        
        # Create dashboard
        dashboard = {
            'title': title,
            'time': time_range,
            'timezone': 'browser',
            'refresh': '30s',
            'timepicker': {
                'refresh_intervals': refresh_intervals,
                'time_options': ['5m', '15m', '1h', '6h', '12h', '24h', '2d', '7d', '30d']
            },
            'panels': panel_objects,
            'templating': {
                'list': [
                    {
                        'name': 'instance',
                        'label': 'Instance',
                        'type': 'query',
                        'query': 'label_values(up, instance)',
                        'refresh': 1,
                        'current': {
                            'selected': False,
                            'text': 'All',
                            'value': ''
                        }
                    }
                ]
            },
            'annotations': {
                'list': [
                    {
                        'name': 'Annotations & Alerts',
                        'datasource': '-- Grafana --',
                        'enable': True,
                        'iconColor': 'rgba(255, 96, 96, 1)',
                        'type': 'dashboard'
                    }
                ]
            }
        }
        
        return dashboard
    
    def generate_alert_rule(
        self,
        name: str = "High Error Rate",
        condition: str = "avg() > 10",
        for_duration: str = "5m",
        severity: str = "critical",
        summary: Optional[str] = None,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate an alert rule configuration.
        
        Args:
            name: Alert name
            condition: Alert condition expression
            for_duration: Duration the condition must be true before alerting
            severity: Alert severity (critical, warning, info)
            summary: Alert summary
            description: Alert description
            
        Returns:
            Alert rule configuration
        """
        if summary is None:
            summary = f"{name} is {condition} for {for_duration}"
        
        if description is None:
            description = f"The condition {condition} has been true for {for_duration}"
        
        return {
            'alert': name,
            'expr': condition,
            'for': for_duration,
            'labels': {
                'severity': severity,
                'team': 'devops'
            },
            'annotations': {
                'summary': summary,
                'description': description
            }
        }

# Example usage
if __name__ == "__main__":
    import json
    
    # Initialize generator
    generator = MockDataGenerator(seed=42)
    
    # Generate simple metrics
    print("Generating CPU metrics...")
    cpu_metrics = generator.generate_metrics(
        "cpu_usage_percent",
        min_value=0,
        max_value=100,
        trend="stable",
        noise=2.0,
        seasonal_pattern={
            'period': 24 * 3600,  # Daily pattern
            'amplitude': 20.0
        },
        anomalies=[
            {'type': 'spike', 'probability': 0.05},
            {'type': 'drop', 'probability': 0.02}
        ]
    )
    
    # Generate Prometheus-style metrics with labels
    print("Generating HTTP request metrics...")
    http_metrics = generator.generate_prometheus_metrics(
        "http_requests_total",
        label_config={
            'method': ['GET', 'POST', 'PUT', 'DELETE'],
            'status': ['200', '400', '404', '500'],
            'path': ['/api/v1/users', '/api/v1/products', '/api/v1/orders']
        },
        min_value=0,
        max_value=1000,
        trend='increasing',
        noise=50.0
    )
    
    # Generate a sample dashboard
    print("Generating sample dashboard...")
    dashboard = generator.generate_grafana_dashboard(
        title="Sample Monitoring Dashboard",
        panels=4
    )
    
    # Save examples to files
    with open('sample_cpu_metrics.json', 'w') as f:
        json.dump(cpu_metrics[:100], f, indent=2)  # Save first 100 points
    
    with open('sample_http_metrics.json', 'w') as f:
        json.dump(http_metrics[:200], f, indent=2)  # Save first 200 points
    
    with open('sample_dashboard.json', 'w') as f:
        json.dump(dashboard, f, indent=2)
    
    print("Sample data generated successfully!")
    print("- sample_cpu_metrics.json: CPU usage metrics")
    print("- sample_http_metrics.json: HTTP request metrics with labels")
    print("- sample_dashboard.json: Sample Grafana dashboard")
