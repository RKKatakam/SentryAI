import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import aiohttp
import json

from ..mcp_server import MonitoringSystem, Alert, Metric, MonitoringSystemType

class GrafanaSystem(MonitoringSystem):
    """Grafana monitoring system implementation"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.system_type = MonitoringSystemType.GRAFANA
        self.base_url = config.get("url", "http://localhost:3000")
        self.api_key = config.get("api_key", "")
        self.session = None
    
    async def connect(self) -> bool:
        """Establish connection to Grafana"""
        self.session = aiohttp.ClientSession(
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
        )
        
        try:
            # Test the connection
            async with self.session.get(f"{self.base_url}/api/health") as response:
                if response.status == 200:
                    self.connected = True
                    return True
                return False
        except Exception as e:
            print(f"Error connecting to Grafana: {str(e)}")
            return False
    
    async def disconnect(self) -> None:
        """Close connection to Grafana"""
        if self.session:
            await self.session.close()
            self.connected = False
    
    async def get_alerts(self, filters: Optional[Dict[str, Any]] = None) -> List[Alert]:
        """Retrieve alerts from Grafana"""
        if not self.connected:
            raise RuntimeError("Not connected to Grafana")
        
        try:
            # Build query parameters
            params = {}
            if filters:
                if "state" in filters:
                    params["state"] = filters["state"]
                if "query" in filters:
                    params["query"] = filters["query"]
                if "dashboard_uid" in filters:
                    params["dashboardUID"] = filters["dashboard_uid"]
            
            # Get alerts from Grafana
            async with self.session.get(
                f"{self.base_url}/api/alertmanager/grafana/api/v2/alerts",
                params=params
            ) as response:
                response.raise_for_status()
                alerts_data = await response.json()
            
            # Convert to Alert objects
            alerts = []
            for alert_data in alerts_data:
                alert = Alert(
                    id=alert_data.get("fingerprint"),
                    name=alert_data.get("labels", {}).get("alertname", "Unknown"),
                    status=alert_data.get("status", {}).get("state", "unknown"),
                    severity=alert_data.get("labels", {}).get("severity", "none"),
                    description=alert_data.get("annotations", {}).get("description", ""),
                    timestamp=datetime.fromisoformat(alert_data["startsAt"].replace("Z", "+00:00")),
                    source=self.system_type,
                    metadata={
                        "dashboard_uid": alert_data.get("dashboardUid"),
                        "panel_id": alert_data.get("panelId"),
                        "labels": alert_data.get("labels", {}),
                        "annotations": alert_data.get("annotations", {})
                    }
                )
                alerts.append(alert)
            
            return alerts
            
        except Exception as e:
            print(f"Error getting Grafana alerts: {str(e)}")
            raise
    
    async def get_metrics(self, query: str, start_time: datetime, end_time: datetime) -> List[Metric]:
        """Retrieve metrics from Grafana"""
        if not self.connected:
            raise RuntimeError("Not connected to Grafana")
        
        try:
            # For Grafana, we'll use the Explore API to query metrics
            payload = {
                "queries": [
                    {
                        "expr": query,
                        "refId": "A",
                        "range": True,
                        "datasource": {
                            "type": "prometheus",
                            "uid": "prometheus"  # This assumes a Prometheus datasource is configured
                        }
                    }
                ],
                "from": int(start_time.timestamp() * 1000),  # Convert to milliseconds
                "to": int(end_time.timestamp() * 1000)
            }
            
            async with self.session.post(
                f"{self.base_url}/api/ds/query",
                json=payload
            ) as response:
                response.raise_for_status()
                result = await response.json()
            
            # Parse the result into Metric objects
            metrics = []
            for series in result.get("results", {}).get("A", {}).get("frames", []):
                # This is a simplified example - actual implementation depends on the response format
                for i, value in enumerate(series.get("data", {}).get("values", [])[1]):
                    metric = Metric(
                        name=query,
                        value=float(value),
                        timestamp=datetime.fromtimestamp(series["data"]["values"][0][i] / 1000),  # Convert from ms to seconds
                        tags=series.get("schema", {}).get("fields", [{}])[0].get("labels", {}),
                        source=self.system_type
                    )
                    metrics.append(metric)
            
            return metrics
            
        except Exception as e:
            print(f"Error getting Grafana metrics: {str(e)}")
            raise
    
    async def resolve_alert(self, alert_id: str, comment: str = "") -> bool:
        """Resolve an alert in Grafana"""
        if not self.connected:
            raise RuntimeError("Not connected to Grafana")
        
        try:
            # For Grafana Alertmanager, we need to silence the alert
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
                "comment": comment or "Resolved by MCP Server",
                "status": {
                    "state": "suppressed"
                }
            }
            
            async with self.session.post(
                f"{self.base_url}/api/alertmanager/grafana/api/v2/silences",
                json=silence_payload
            ) as response:
                response.raise_for_status()
                return True
                
        except Exception as e:
            print(f"Error resolving Grafana alert: {str(e)}")
            return False
