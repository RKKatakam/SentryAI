"""
Mock Prometheus Client

Provides a mock implementation of a Prometheus client for testing and development.
"""
import random
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple
import re
import logging
from .mock_data_generator import MockDataGenerator

logger = logging.getLogger(__name__)

class MockPrometheusClient:
    """Mock Prometheus client that generates realistic test data."""
    
    def __init__(self, url: str = "http://localhost:9090"):
        """
        Initialize the mock Prometheus client.
        
        Args:
            url: Base URL of the Prometheus server (not used in mock)
        """
        self.url = url
        self.generator = MockDataGenerator(seed=42)
        self.metrics_metadata = self._initialize_metrics_metadata()
        self.alerts = self._initialize_mock_alerts()
    
    def _initialize_metrics_metadata(self) -> Dict[str, Dict]:
        """Initialize mock metrics metadata."""
        return {
            # CPU metrics
            'process_cpu_seconds_total': {
                'type': 'counter',
                'help': 'Total user and system CPU time spent in seconds.',
                'labels': ['instance', 'job']
            },
            'node_cpu_seconds_total': {
                'type': 'counter',
                'help': 'Seconds the CPUs spent in each mode.',
                'labels': ['cpu', 'mode', 'instance', 'job']
            },
            
            # Memory metrics
            'process_resident_memory_bytes': {
                'type': 'gauge',
                'help': 'Resident memory size in bytes.',
                'labels': ['instance', 'job']
            },
            'node_memory_MemTotal_bytes': {
                'type': 'gauge',
                'help': 'Memory information field node_memory_MemTotal_bytes.',
                'labels': ['instance', 'job']
            },
            
            # HTTP metrics
            'http_requests_total': {
                'type': 'counter',
                'help': 'Total number of HTTP requests',
                'labels': ['method', 'status', 'endpoint', 'instance', 'job']
            },
            'http_request_duration_seconds': {
                'type': 'histogram',
                'help': 'HTTP request duration in seconds',
                'labels': ['method', 'status', 'endpoint', 'instance', 'job']
            },
            
            # Business metrics
            'orders_processed_total': {
                'type': 'counter',
                'help': 'Total number of orders processed',
                'labels': ['status', 'payment_method', 'region']
            },
            'order_value_usd': {
                'type': 'histogram',
                'help': 'Order value in USD',
                'labels': ['product_category', 'region']
            }
        }
    
    def _initialize_mock_alerts(self) -> List[Dict]:
        """Initialize mock alert rules."""
        return [
            {
                'name': 'HighErrorRate',
                'query': 'rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m]) > 0.1',
                'duration': '10m',
                'labels': {
                    'severity': 'critical',
                    'team': 'web'
                },
                'annotations': {
                    'summary': 'High error rate on {{ $labels.instance }}',
                    'description': '{{ $labels.instance }} has a high error rate: {{ $value }}'
                }
            },
            {
                'name': 'HighLatency',
                'query': 'histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, instance)) > 1',
                'duration': '5m',
                'labels': {
                    'severity': 'warning',
                    'team': 'web'
                },
                'annotations': {
                    'summary': 'High latency on {{ $labels.instance }}',
                    'description': '{{ $labels.instance }} has high p99 latency: {{ $value }}s'
                }
            },
            {
                'name': 'HighCPU',
                'query': '100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100 > 80',
                'duration': '10m',
                'labels': {
                    'severity': 'warning',
                    'team': 'infra'
                },
                'annotations': {
                    'summary': 'High CPU usage on {{ $labels.instance }}',
                    'description': '{{ $labels.instance }} has high CPU usage: {{ $value }}%'
                }
            }
        ]
    
    # Metric Metadata Methods
    
    async def get_metric_metadata(self, metric_name: str = None) -> Dict:
        """
        Get metadata about metrics.
        
        Args:
            metric_name: Optional metric name to filter by
            
        Returns:
            Dictionary of metric metadata
        """
        if metric_name:
            return {metric_name: self.metrics_metadata.get(metric_name, {})}
        return self.metrics_metadata
    
    async def get_metric_labels(self, metric_name: str) -> List[str]:
        """
        Get label names for a metric.
        
        Args:
            metric_name: Name of the metric
            
        Returns:
            List of label names
        """
        return self.metrics_metadata.get(metric_name, {}).get('labels', [])
    
    # Query Methods
    
    async def query(self, query: str, time: datetime = None, timeout: float = None) -> Dict:
        """
        Perform a PromQL query.
        
        Args:
            query: PromQL query string
            time: Evaluation timestamp (defaults to now)
            timeout: Evaluation timeout in seconds
            
        Returns:
            Query result in Prometheus format
        """
        time = time or datetime.utcnow()
        
        # Handle different query types
        if query.startswith('count(') or 'count_over_time(' in query:
            return self._handle_count_query(query, time)
        elif 'rate(' in query or 'increase(' in query:
            return self._handle_rate_query(query, time)
        elif 'histogram_quantile(' in query:
            return self._handle_histogram_quantile(query, time)
        elif 'avg(' in query or 'sum(' in query or 'min(' in query or 'max(' in query:
            return self._handle_aggregation_query(query, time)
        else:
            return self._handle_instant_query(query, time)
    
    async def query_range(
        self, 
        query: str, 
        start_time: datetime, 
        end_time: datetime, 
        step: str,
        timeout: float = None
    ) -> Dict:
        """
        Perform a PromQL range query.
        
        Args:
            query: PromQL query string
            start_time: Start time for the range query
            end_time: End time for the range query
            step: Resolution step width in duration format (e.g., '15s', '1m')
            timeout: Evaluation timeout in seconds
            
        Returns:
            Range query result in Prometheus format
        """
        # Parse step to seconds
        step_seconds = self._parse_duration(step)
        
        # Generate time points
        current = start_time
        timestamps = []
        while current <= end_time:
            timestamps.append(current)
            current += timedelta(seconds=step_seconds)
        
        # Generate mock data
        metric_name = self._extract_metric_name(query)
        metric_type = self.metrics_metadata.get(metric_name, {}).get('type', 'gauge')
        
        # For range queries, we return a matrix (list of time series)
        series = []
        
        # Generate 1-3 series based on the query
        for i in range(1, random.randint(2, 4)):
            # Generate labels
            labels = self._generate_labels_for_metric(metric_name, i)
            
            # Generate values for each timestamp
            values = []
            base_value = random.uniform(10, 100)
            
            for ts in timestamps:
                # Add some variation based on time
                time_factor = (ts.timestamp() % 86400) / 86400  # Daily pattern
                value = base_value * (0.8 + 0.4 * time_factor)  # 20% daily variation
                
                # Add some noise
                value += random.uniform(-5, 5)
                
                # Ensure positive values for counters
                if metric_type == 'counter':
                    value = abs(value)
                
                values.append((ts.timestamp(), value))
            
            series.append({
                'metric': labels,
                'values': values
            })
        
        return {
            'status': 'success',
            'data': {
                'resultType': 'matrix',
                'result': series
            }
        }
    
    def _handle_count_query(self, query: str, time: datetime) -> Dict:
        """Handle count() or count_over_time() queries."""
        # Extract the inner query
        inner_match = re.search(r'count\(([^)]+)\)', query)
        if not inner_match:
            return self._create_error_result('invalid_query', "Invalid count query")
        
        inner_query = inner_match.group(1).strip()
        
        # For simplicity, return a fixed count between 5-15
        count = random.randint(5, 15)
        
        return {
            'status': 'success',
            'data': {
                'resultType': 'scalar',
                'result': [time.timestamp(), str(count)]
            }
        }
    
    def _handle_rate_query(self, query: str, time: datetime) -> Dict:
        """Handle rate() or increase() queries."""
        # Extract the inner query and time window
        match = re.search(r'(rate|increase)\(([^,]+)\[(\d+[smhdw])\]\)', query)
        if not match:
            return self._create_error_result('invalid_query', "Invalid rate/increase query")
        
        metric_name = self._extract_metric_name(match.group(2))
        
        # For simplicity, return a fixed rate between 0.1 and 10.0
        rate = random.uniform(0.1, 10.0)
        
        return {
            'status': 'success',
            'data': {
                'resultType': 'vector',
                'result': [
                    {
                        'metric': {'__name__': metric_name},
                        'value': [time.timestamp(), str(rate)]
                    }
                ]
            }
        }
    
    def _handle_histogram_quantile(self, query: str, time: datetime) -> Dict:
        """Handle histogram_quantile() queries."""
        # Extract the quantile and inner query
        match = re.search(r'histogram_quantile\(([^,]+),\s*([^)]+)\)', query)
        if not match:
            return self._create_error_result('invalid_query', "Invalid histogram_quantile query")
        
        quantile = float(match.group(1))
        inner_query = match.group(2)
        
        # For simplicity, return a fixed value based on the quantile
        value = quantile * 2.0  # Just an example formula
        
        return {
            'status': 'success',
            'data': {
                'resultType': 'vector',
                'result': [
                    {
                        'metric': {},
                        'value': [time.timestamp(), str(value)]
                    }
                ]
            }
        }
    
    def _handle_aggregation_query(self, query: str, time: datetime) -> Dict:
        """Handle aggregation queries (avg, sum, min, max, etc.)."""
        # Extract the aggregation function and inner query
        match = re.search(r'(avg|sum|min|max|count|stddev|stdvar|quantile)\(([^)]+)\)', query)
        if not match:
            return self._create_error_result('invalid_query', f"Unsupported aggregation: {query}")
        
        agg_func = match.group(1)
        
        # For simplicity, return a fixed value based on the aggregation function
        values = {
            'avg': 50.0,
            'sum': 100.0,
            'min': 10.0,
            'max': 90.0,
            'count': 5.0,
            'stddev': 5.0,
            'stdvar': 25.0,
            'quantile': 75.0
        }
        
        value = values.get(agg_func, 0.0)
        
        return {
            'status': 'success',
            'data': {
                'resultType': 'scalar',
                'result': [time.timestamp(), str(value)]
            }
        }
    
    def _handle_instant_query(self, query: str, time: datetime) -> Dict:
        """Handle instant queries (direct metric lookups)."""
        metric_name = self._extract_metric_name(query)
        
        # For simplicity, return a fixed value based on the metric name
        value = random.uniform(0, 100)
        
        # For counters, ensure the value is always increasing
        if self.metrics_metadata.get(metric_name, {}).get('type') == 'counter':
            value = time.timestamp() % 1000000  # Simple increasing value
        
        return {
            'status': 'success',
            'data': {
                'resultType': 'vector',
                'result': [
                    {
                        'metric': {'__name__': metric_name},
                        'value': [time.timestamp(), str(value)]
                    }
                ]
            }
        }
    
    # Alert Methods
    
    async def get_alerts(self) -> Dict:
        """
        Get the list of all active alerts.
        
        Returns:
            Dictionary containing active alerts
        """
        active_alerts = []
        
        for i, alert in enumerate(self.alerts):
            # Randomly decide if this alert is active
            if random.random() < 0.3:  # 30% chance of being active
                active_alerts.append({
                    'labels': {
                        'alertname': alert['name'],
                        'severity': alert['labels'].get('severity', 'warning'),
                        'instance': f'instance-{random.randint(1, 5)}',
                        'job': 'mock-job'
                    },
                    'annotations': {
                        'summary': f'This is a mock alert for {alert["name"]}',
                        'description': f'This alert is active because of simulated conditions.'
                    },
                    'state': 'firing',
                    'activeAt': (datetime.utcnow() - timedelta(minutes=random.randint(1, 60))).isoformat() + 'Z',
                    'value': str(random.uniform(0.1, 100.0))
                })
        
        return {
            'status': 'success',
            'data': {
                'alerts': active_alerts
            }
        }
    
    async def get_rules(self) -> Dict:
        """
        Get the list of all configured rules.
        
        Returns:
            Dictionary containing rule groups
        """
        return {
            'status': 'success',
            'data': {
                'groups': [
                    {
                        'name': 'mock-group',
                        'file': '/etc/prometheus/rules/mock.rules',
                        'rules': self.alerts,
                        'interval': 15,
                        'evaluationTime': 0.001,
                        'lastEvaluation': datetime.utcnow().isoformat() + 'Z'
                    }
                ]
            }
        }
    
    # Target Methods
    
    async def get_targets(self) -> Dict:
        """
        Get the list of all configured targets.
        
        Returns:
            Dictionary containing target information
        """
        return {
            'status': 'success',
            'data': {
                'activeTargets': [
                    {
                        'discoveredLabels': {
                            '__address__': 'localhost:9090',
                            '__metrics_path__': '/metrics',
                            '__scheme__': 'http',
                            'job': 'prometheus'
                        },
                        'labels': {
                            'instance': 'localhost:9090',
                            'job': 'prometheus'
                        },
                        'scrapePool': 'prometheus',
                        'scrapeUrl': 'http://localhost:9090/metrics',
                        'lastError': '',
                        'lastScrape': (datetime.utcnow() - timedelta(seconds=10)).isoformat() + 'Z',
                        'lastScrapeDuration': 0.005,
                        'health': 'up',
                        'scrapeInterval': '15s',
                        'scrapeTimeout': '10s'
                    }
                ],
                'droppedTargets': []
            }
        }
    
    # Helper Methods
    
    def _extract_metric_name(self, query: str) -> str:
        """Extract the base metric name from a query."""
        # Remove all non-alphanumeric and non-underscore characters
        clean_query = re.sub(r'[^a-zA-Z0-9_{}]', ' ', query)
        
        # Look for metric names (words that start with a letter and contain letters, numbers, or underscores)
        matches = re.findall(r'\b([a-zA-Z_][a-zA-Z0-9_]*)\b', clean_query)
        
        # Return the first match that's not a function or operator
        for match in matches:
            if match.lower() not in ['rate', 'increase', 'sum', 'avg', 'min', 'max', 'count', 'by', 'without', 'group_left', 'group_right']:
                return match
        
        return 'unknown_metric'
    
    def _generate_labels_for_metric(self, metric_name: str, series_num: int) -> Dict[str, str]:
        """Generate realistic labels for a metric."""
        labels = {'__name__': metric_name}
        
        # Add labels based on metric metadata
        if metric_name in self.metrics_metadata:
            for label in self.metrics_metadata[metric_name].get('labels', []):
                if label == 'instance':
                    labels[label] = f'instance-{series_num}.example.com'
                elif label == 'job':
                    labels[label] = 'mock-job'
                elif label == 'status':
                    labels[label] = random.choice(['200', '400', '404', '500'])
                elif label == 'method':
                    labels[label] = random.choice(['GET', 'POST', 'PUT', 'DELETE'])
                elif label == 'endpoint':
                    labels[label] = random.choice(['/api/v1/users', '/api/v1/products', '/api/v1/orders'])
                elif label == 'cpu':
                    labels[label] = f'cpu{series_num-1}'
                elif label == 'mode':
                    labels[label] = random.choice(['user', 'system', 'iowait', 'idle'])
                else:
                    labels[label] = f'value{series_num}'
        
        return labels
    
    def _parse_duration(self, duration: str) -> int:
        """Parse a duration string into seconds."""
        units = {
            's': 1,
            'm': 60,
            'h': 60 * 60,
            'd': 24 * 60 * 60,
            'w': 7 * 24 * 60 * 60,
            'y': 365 * 24 * 60 * 60
        }
        
        if not duration:
            return 0
        
        match = re.match(r'^(\d+)([smhdwy])$', duration.lower())
        if not match:
            return 0
        
        value = int(match.group(1))
        unit = match.group(2)
        
        return value * units.get(unit, 1)
    
    def _create_error_result(self, error_type: str, error: str) -> Dict:
        """Create an error result."""
        return {
            'status': 'error',
            'errorType': error_type,
            'error': error
        }

# Example usage
if __name__ == "__main__":
    import asyncio
    
    async def main():
        # Initialize client
        client = MockPrometheusClient()
        
        # Get metric metadata
        print("Getting metric metadata...")
        metadata = await client.get_metric_metadata()
        print(f"Available metrics: {list(metadata.keys())}")
        
        # Execute a query
        print("\nExecuting instant query...")
        result = await client.query("rate(http_requests_total[5m])")
        print(f"Query result: {result}")
        
        # Execute a range query
        print("\nExecuting range query...")
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=1)
        range_result = await client.query_range(
            "http_requests_total",
            start_time=start_time,
            end_time=end_time,
            step="1m"
        )
        print(f"Range query returned {len(range_result['data']['result'])} series")
        
        # Get active alerts
        print("\nGetting active alerts...")
        alerts = await client.get_alerts()
        print(f"Found {len(alerts['data']['alerts'])} active alerts")
        for alert in alerts['data']['alerts'][:3]:  # Show first 3
            print(f"- {alert['labels']['alertname']} ({alert['labels']['severity']}): {alert['annotations']['summary']}")
    
    asyncio.run(main())
