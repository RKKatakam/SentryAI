import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import aiohttp
import json

from ..mcp_server import MonitoringSystem, Alert, Metric, MonitoringSystemType

class PrometheusSystem(MonitoringSystem):
    """Prometheus monitoring system implementation"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.system_type = MonitoringSystemType.PROMETHEUS
        self.base_url = config.get("url", "http://localhost:9090")
        self.session = None
    
    async def connect(self) -> bool:
        """Establish connection to Prometheus"""
        self.session = aiohttp.ClientSession()
        
        try:
            # Test the connection
            async with self.session.get(f"{self.base_url}/-/healthy") as response:
                if response.status == 200:
                    self.connected = True
                    return True
                return False
        except Exception as e:
            print(f"Error connecting to Prometheus: {str(e)}")
            return False
    
    async def disconnect(self) -> None:
        """Close connection to Prometheus"""
        if self.session:
            await self.session.close()
            self.connected = False
    
    async def get_alerts(self, filters: Optional[Dict[str, Any]] = None) -> List[Alert]:
        """Retrieve alerts from Prometheus Alertmanager"""
        if not self.connected:
            raise RuntimeError("Not connected to Prometheus")
        
        try:
            # Get alerts from Alertmanager
            async with self.session.get(
                f"{self.base_url}/api/v1/alerts"
            ) as response:
                response.raise_for_status()
                result = await response.json()
            
            alerts = []
            for alert_data in result.get("data", {}).get("alerts", []):
                # Parse alert status
                status = alert_data.get("state", "unknown").lower()
                if status == "firing":
                    status = "alerting"
                
                # Create Alert object
                alert = Alert(
                    id=alert_data.get("fingerprint", ""),
                    name=alert_data.get("labels", {}).get("alertname", "unknown"),
                    status=status,
                    severity=alert_data.get("labels", {}).get("severity", "none"),
                    description=alert_data.get("annotations", {}).get("description", ""),
                    timestamp=datetime.fromisoformat(alert_data.get("startsAt", datetime.utcnow().isoformat()).replace("Z", "+00:00")),
                    source=self.system_type,
                    metadata={
                        "generatorURL": alert_data.get("generatorURL"),
                        "labels": alert_data.get("labels", {}),
                        "annotations": alert_data.get("annotations", {})
                    }
                )
                alerts.append(alert)
            
            return alerts
            
        except Exception as e:
            print(f"Error getting Prometheus alerts: {str(e)}")
            raise
    
    async def get_metrics(self, query: str, start_time: datetime, end_time: datetime) -> List[Metric]:
        """Retrieve metrics from Prometheus"""
        if not self.connected:
            raise RuntimeError("Not connected to Prometheus")
        
        try:
            # Convert times to Prometheus timestamps (seconds since epoch)
            start_ts = int(start_time.timestamp())
            end_ts = int(end_time.timestamp())
            step = max(1, (end_ts - start_ts) // 100)  # Aim for ~100 data points
            
            # Execute range query
            params = {
                "query": query,
                "start": start_ts,
                "end": end_ts,
                "step": f"{step}s"
            }
            
            async with self.session.get(
                f"{self.base_url}/api/v1/query_range",
                params=params
            ) as response:
                response.raise_for_status()
                result = await response.json()
            
            # Parse the result into Metric objects
            metrics = []
            for series in result.get("data", {}).get("result", []):
                metric_name = series.get("metric", {}).get("__name__", query)
                
                # Get all labels except __name__
                tags = {k: v for k, v in series.get("metric", {}).items() if k != "__name__"}
                
                # Add each data point as a separate metric
                for value_pair in series.get("values", []):
                    if len(value_pair) >= 2:
                        timestamp, value = value_pair[0], float(value_pair[1])
                        metric = Metric(
                            name=metric_name,
                            value=value,
                            timestamp=datetime.fromtimestamp(timestamp),
                            tags=tags,
                            source=self.system_type
                        )
                        metrics.append(metric)
            
            return metrics
            
        except Exception as e:
            print(f"Error getting Prometheus metrics: {str(e)}")
            raise
    
    async def resolve_alert(self, alert_id: str, comment: str = "") -> bool:
        """Resolve an alert in Alertmanager"""
        if not self.connected:
            raise RuntimeError("Not connected to Prometheus")
        
        try:
            # Create silence to suppress the alert
            silence_payload = {
                "matchers": [
                    {
                        "name": "fingerprint",
                        "value": alert_id,
                        "isRegex": False
                    }
                ],
                "startsAt": datetime.utcnow().isoformat() + "Z",
                "endsAt": (datetime.utcnow() + timedelta(hours=1)).isoformat() + "Z",  # Silence for 1 hour
                "createdBy": "MCP Server",
                "comment": comment or "Resolved by MCP Server"
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v2/silences",
                json=silence_payload
            ) as response:
                response.raise_for_status()
                return True
                
        except Exception as e:
            print(f"Error resolving Prometheus alert: {str(e)}")
            return False
