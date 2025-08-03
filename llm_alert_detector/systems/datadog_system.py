import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import aiohttp
import json

from ..mcp_server import MonitoringSystem, Alert, Metric, MonitoringSystemType

class DatadogSystem(MonitoringSystem):
    """Datadog monitoring system implementation"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.system_type = MonitoringSystemType.DATADOG
        self.api_key = config.get("api_key", "")
        self.app_key = config.get("app_key", "")
        self.base_url = "https://api.datadoghq.com/api"
        self.session = None
    
    async def connect(self) -> bool:
        """Establish connection to Datadog"""
        if not self.api_key or not self.app_key:
            print("Error: Datadog API key and App key are required")
            return False
            
        self.session = aiohttp.ClientSession(
            headers={
                "DD-API-KEY": self.api_key,
                "DD-APPLICATION-KEY": self.app_key,
                "Content-Type": "application/json"
            }
        )
        
        try:
            # Test the connection by getting the current user
            async with self.session.get(
                f"{self.base_url}/v1/validate"
            ) as response:
                if response.status == 200:
                    self.connected = True
                    return True
                return False
        except Exception as e:
            print(f"Error connecting to Datadog: {str(e)}")
            return False
    
    async def disconnect(self) -> None:
        """Close connection to Datadog"""
        if self.session:
            await self.session.close()
            self.connected = False
    
    async def get_alerts(self, filters: Optional[Dict[str, Any]] = None) -> List[Alert]:
        """Retrieve active alerts from Datadog"""
        if not self.connected:
            raise RuntimeError("Not connected to Datadog")
        
        try:
            # Get active monitors (alerts) from Datadog
            params = {
                "group_states": "alert,warn"  # Only get monitors in alert or warning state
            }
            
            # Apply filters if provided
            if filters:
                if "query" in filters:
                    params["query"] = filters["query"]
                if "tags" in filters:
                    params["tags"] = ",".join(f"{k}:{v}" for k, v in filters["tags"].items())
            
            async with self.session.get(
                f"{self.base_url}/v1/monitor",
                params=params
            ) as response:
                response.raise_for_status()
                monitors = await response.json()
            
            # Convert to Alert objects
            alerts = []
            for monitor in monitors:
                # Get the current state of the monitor
                state = monitor.get("overall_state", "UNKNOWN").lower()
                if state == "alert":
                    status = "alerting"
                elif state == "warn":
                    status = "warning"
                else:
                    status = state
                
                # Create Alert object
                alert = Alert(
                    id=str(monitor.get("id", "")),
                    name=monitor.get("name", "Unnamed Monitor"),
                    status=status,
                    severity=monitor.get("priority") or "none",
                    description=monitor.get("message", ""),
                    timestamp=datetime.fromtimestamp(monitor.get("modified_ts", 0) / 1000),  # Convert ms to seconds
                    source=self.system_type,
                    metadata={
                        "type": monitor.get("type"),
                        "query": monitor.get("query"),
                        "options": monitor.get("options", {}),
                        "tags": monitor.get("tags", [])
                    }
                )
                alerts.append(alert)
            
            return alerts
            
        except Exception as e:
            print(f"Error getting Datadog alerts: {str(e)}")
            raise
    
    async def get_metrics(self, query: str, start_time: datetime, end_time: datetime) -> List[Metric]:
        """Retrieve metrics from Datadog"""
        if not self.connected:
            raise RuntimeError("Not connected to Datadog")
        
        try:
            # Convert times to Unix timestamps (seconds)
            start_ts = int(start_time.timestamp())
            end_ts = int(end_time.timestamp())
            
            # Execute query
            payload = {
                "from": start_ts,
                "to": end_ts,
                "queries": [
                    {
                        "data_source": "metrics",
                        "name": "query1",
                        "query": query
                    }
                ]
            }
            
            async with self.session.post(
                f"{self.base_url}/v1/query/timeseries",
                json=payload
            ) as response:
                response.raise_for_status()
                result = await response.json()
            
            # Parse the result into Metric objects
            metrics = []
            for series in result.get("series", []):
                metric_name = series.get("metric", query)
                tags = {}
                
                # Parse tags if available
                for tag in series.get("tag_set", []):
                    if ":" in tag:
                        k, v = tag.split(":", 1)
                        tags[k] = v
                
                # Add each data point as a separate metric
                for point in series.get("pointlist", []):
                    if len(point) >= 2:
                        timestamp_ms, value = point[0], point[1]
                        if value is not None:  # Only include valid data points
                            metric = Metric(
                                name=metric_name,
                                value=float(value),
                                timestamp=datetime.fromtimestamp(timestamp_ms / 1000),  # Convert ms to seconds
                                tags=tags,
                                source=self.system_type
                            )
                            metrics.append(metric)
            
            return metrics
            
        except Exception as e:
            print(f"Error getting Datadog metrics: {str(e)}")
            raise
    
    async def resolve_alert(self, alert_id: str, comment: str = "") -> bool:
        """Resolve an alert in Datadog"""
        if not self.connected:
            raise RuntimeError("Not connected to Datadog")
        
        try:
            # In Datadog, we can mute a monitor to resolve the alert
            mute_payload = {
                "message": comment or "Resolved by MCP Server",
                "end": int((datetime.now() + timedelta(hours=1)).timestamp())  # Mute for 1 hour
            }
            
            async with self.session.post(
                f"{self.base_url}/v1/monitor/{alert_id}/mute",
                json=mute_payload
            ) as response:
                if response.status == 200:
                    return True
                
                # If we got an error, try to get more details
                error = await response.text()
                print(f"Error muting Datadog monitor {alert_id}: {error}")
                return False
                
        except Exception as e:
            print(f"Error resolving Datadog alert: {str(e)}")
            return False
