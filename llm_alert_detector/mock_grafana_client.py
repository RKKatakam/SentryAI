"""
Mock Grafana Client

Provides a mock implementation of a Grafana client for testing and development.
"""
import json
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union
from pathlib import Path
import logging
from .mock_data_generator import MockDataGenerator

logger = logging.getLogger(__name__)

class MockGrafanaClient:
    """Mock Grafana client that generates realistic test data."""
    
    def __init__(self, api_url: str = "http://localhost:3000", api_key: str = None):
        """
        Initialize the mock Grafana client.
        
        Args:
            api_url: Base URL of the Grafana API (not used in mock)
            api_key: API key for authentication (not used in mock)
        """
        self.api_url = api_url
        self.api_key = api_key or "mock_api_key"
        self.generator = MockDataGenerator()
        self.dashboards = {}
        self.alerts = {}
        self._initialize_mock_data()
    
    def _initialize_mock_data(self):
        """Initialize the mock data store with sample dashboards and alerts."""
        # Generate some sample dashboards
        dashboard_templates = [
            ("Kubernetes / Compute Resources / Cluster", "kubernetes"),
            ("Node Exporter Full", "prometheus"),
            ("Spring Boot Dashboard", "spring-boot"),
            ("MySQL Overview", "mysql"),
            ("Redis Dashboard", "redis")
        ]
        
        for title, uid in dashboard_templates:
            self.dashboards[uid] = self.generator.generate_grafana_dashboard(
                title=title,
                panels=random.randint(3, 8)
            )
            self.dashboards[uid]['uid'] = uid
            self.dashboards[uid]['id'] = random.randint(1, 1000)
        
        # Generate some sample alerts
        alert_templates = [
            ("High CPU Usage", "avg(rate(container_cpu_usage_seconds_total[5m])) by (container_name) * 100 > 80"),
            ("High Memory Usage", "(container_memory_usage_bytes / container_spec_memory_limit_bytes) * 100 > 80"),
            ("High Error Rate", "rate(http_requests_total{status=~\"5..\"}[5m]) / rate(http_requests_total[5m]) > 0.01"),
            ("High Latency", "histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le)) > 1"),
            ("Pod CrashLooping", "increase(kube_pod_container_status_restarts_total[1h]) > 5")
        ]
        
        for i, (name, condition) in enumerate(alert_templates, 1):
            self.alerts[str(i)] = self.generator.generate_alert_rule(
                name=name,
                condition=condition,
                severity=random.choice(["critical", "warning"])
            )
    
    # Dashboard Methods
    
    async def get_dashboards(self) -> List[Dict]:
        """Get all dashboards."""
        return [
            {
                'id': db['id'],
                'uid': db['uid'],
                'title': db['title'],
                'uri': f"db/{db['uid']}",
                'url': f"/d/{db['uid']}",
                'folderId': 0,
                'folderUid': 'general',
                'folderTitle': 'General',
                'folderUrl': ''
            }
            for db in self.dashboards.values()
        ]
    
    async def get_dashboard(self, uid: str) -> Dict:
        """Get a dashboard by UID."""
        if uid not in self.dashboards:
            raise ValueError(f"Dashboard with UID {uid} not found")
        
        dashboard = self.dashboards[uid].copy()
        dashboard['meta'] = {
            'type': 'db',
            'canSave': True,
            'canEdit': True,
            'canAdmin': True,
            'canStar': True,
            'canDelete': True,
            'canShare': True,
            'created': (datetime.utcnow() - timedelta(days=30)).isoformat(),
            'updated': (datetime.utcnow() - timedelta(hours=1)).isoformat(),
            'createdBy': 'admin',
            'updatedBy': 'admin',
            'version': 1
        }
        
        return {'dashboard': dashboard, 'meta': dashboard['meta']}
    
    async def search_dashboards(self, query: str = "", tag: str = "") -> List[Dict]:
        """Search for dashboards."""
        results = []
        
        for db in self.dashboards.values():
            if query and query.lower() not in db['title'].lower():
                continue
                
            if tag and tag not in db.get('tags', []):
                continue
                
            results.append({
                'id': db['id'],
                'uid': db['uid'],
                'title': db['title'],
                'uri': f"db/{db['uid']}",
                'url': f"/d/{db['uid']}",
                'folderId': 0,
                'folderUid': 'general',
                'folderTitle': 'General',
                'folderUrl': ''
            })
        
        return results
    
    # Alert Methods
    
    async def get_alerts(self) -> List[Dict]:
        """Get all alert rules."""
        return [
            {'id': alert_id, **alert}
            for alert_id, alert in self.alerts.items()
        ]
    
    async def get_alert(self, alert_id: str) -> Dict:
        """Get an alert rule by ID."""
        if alert_id not in self.alerts:
            raise ValueError(f"Alert with ID {alert_id} not found")
        
        return {'id': alert_id, **self.alerts[alert_id]}
    
    async def get_alert_notifications(self) -> List[Dict]:
        """Get all alert notifications."""
        return [
            {
                'id': 1,
                'name': 'Email Notifications',
                'type': 'email',
                'isDefault': True,
                'created': (datetime.utcnow() - timedelta(days=30)).isoformat(),
                'updated': (datetime.utcnow() - timedelta(days=1)).isoformat()
            },
            {
                'id': 2,
                'name': 'Slack Alerts',
                'type': 'slack',
                'isDefault': False,
                'created': (datetime.utcnow() - timedelta(days=15)).isoformat(),
                'updated': (datetime.utcnow() - timedelta(hours=2)).isoformat()
            }
        ]
    
    # Datasource Methods
    
    async def get_data_sources(self) -> List[Dict]:
        """Get all data sources."""
        return [
            {
                'id': 1,
                'uid': 'prometheus',
                'name': 'Prometheus',
                'type': 'prometheus',
                'typeName': 'Prometheus',
                'typeLogoUrl': 'public/app/plugins/datasource/prometheus/img/prometheus_logo.svg',
                'access': 'proxy',
                'url': 'http://prometheus:9090',
                'isDefault': True
            },
            {
                'id': 2,
                'uid': 'loki',
                'name': 'Loki',
                'type': 'loki',
                'typeName': 'Loki',
                'typeLogoUrl': 'public/app/plugins/datasource/loki/img/loki_icon.svg',
                'access': 'proxy',
                'url': 'http://loki:3100',
                'isDefault': False
            },
            {
                'id': 3,
                'uid': 'elasticsearch',
                'name': 'Elasticsearch',
                'type': 'elasticsearch',
                'typeName': 'Elasticsearch',
                'typeLogoUrl': 'public/app/plugins/datasource/elasticsearch/img/elasticsearch.svg',
                'access': 'proxy',
                'url': 'http://elasticsearch:9200',
                'isDefault': False
            }
        ]
    
    # Query Execution
    
    async def query(
        self, 
        query: Union[str, Dict], 
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        max_data_points: int = 1000
    ) -> List[Dict]:
        """
        Execute a query against the mock data source.
        
        Args:
            query: Query string or dictionary
            from_time: Start time for the query
            to_time: End time for the query
            max_data_points: Maximum number of data points to return
            
        Returns:
            Query results in Grafana's time series format
        """
        # Handle different query formats
        if isinstance(query, dict):
            query_str = query.get('expr', '')
            if not query_str and 'targets' in query:
                # Handle array of targets
                return await self._handle_multiple_queries(query['targets'], from_time, to_time, max_data_points)
        else:
            query_str = query
        
        # Default time range: last hour
        to_time = to_time or datetime.utcnow()
        from_time = from_time or (to_time - timedelta(hours=1))
        
        # Generate mock data based on query
        metric_name = self._extract_metric_name(query_str)
        
        return [
            {
                'target': metric_name,
                'datapoints': self.generator.generate_metrics(
                    metric_name=metric_name,
                    start_time=from_time,
                    end_time=to_time,
                    interval=int((to_time - from_time).total_seconds() / max_data_points) or 1,
                    min_value=0,
                    max_value=100,
                    trend=random.choice(['stable', 'increasing', 'decreasing']),
                    noise=5.0,
                    seasonal_pattern={
                        'period': 24 * 3600,  # Daily pattern
                        'amplitude': 20.0
                    }
                )
            }
        ]
    
    async def _handle_multiple_queries(
        self, 
        targets: List[Dict], 
        from_time: datetime, 
        to_time: datetime, 
        max_data_points: int
    ) -> List[Dict]:
        """Handle multiple query targets."""
        results = []
        
        for target in targets:
            if not target.get('target'):
                continue
                
            query_result = await self.query(
                target.get('expr', ''),
                from_time=from_time,
                to_time=to_time,
                max_data_points=max_data_points
            )
            
            if query_result:
                results.extend(query_result)
        
        return results
    
    def _extract_metric_name(self, query: str) -> str:
        """Extract a metric name from a query string."""
        # Simple extraction - look for the first word that looks like a metric
        words = query.split()
        for word in words:
            if word and word[0].isalpha() and not word.lower() in ['and', 'or', 'by', 'without', 'group_left', 'group_right']:
                # Remove any trailing punctuation
                return word.strip('{}()[],;')
        
        # Default fallback
        return 'unknown_metric'

# Example usage
if __name__ == "__main__":
    import asyncio
    
    async def main():
        # Initialize client
        client = MockGrafanaClient()
        
        # List dashboards
        print("Fetching dashboards...")
        dashboards = await client.get_dashboards()
        print(f"Found {len(dashboards)} dashboards:")
        for db in dashboards[:3]:  # Show first 3
            print(f"- {db['title']} (ID: {db['id']}, UID: {db['uid']})")
        
        # Get a dashboard
        if dashboards:
            print("\nGetting dashboard details...")
            db_uid = dashboards[0]['uid']
            dashboard = await client.get_dashboard(db_uid)
            print(f"Dashboard: {dashboard['dashboard']['title']}")
            print(f"Panels: {len(dashboard['dashboard'].get('panels', []))}")
        
        # List alerts
        print("\nFetching alerts...")
        alerts = await client.get_alerts()
        print(f"Found {len(alerts)} alerts:")
        for alert in alerts[:3]:  # Show first 3
            print(f"- {alert['alert']} (ID: {alert['id']})")
        
        # Execute a query
        print("\nExecuting query...")
        results = await client.query("rate(http_requests_total[5m])")
        print(f"Query returned {len(results)} series")
        if results:
            print(f"First series: {results[0]['target']} with {len(results[0]['datapoints'])} data points")
    
    asyncio.run(main())
