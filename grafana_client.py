import requests
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, timedelta
from pydantic import BaseModel
from config import settings
import logging

logger = logging.getLogger(__name__)

class AlertFilter(BaseModel):
    """Filter criteria for querying alerts"""
    state: Optional[str] = None  # 'alerting', 'pending', 'ok', 'paused', 'no_data'
    dashboard_id: Optional[int] = None
    panel_id: Optional[int] = None
    query: Optional[str] = None  # Text search in alert name, message, and labels

class GrafanaClient:
    def __init__(self):
        self.base_url = settings.GRAFANA_URL
        self.headers = {
            'Authorization': f'Bearer {settings.GRAFANA_API_KEY}',
            'Content-Type': 'application/json'
        }

    def get_alerts(self, time_range: int = 3600) -> List[Dict[str, Any]]:
        """
        Get alerts from Grafana within the specified time range
        """
        end_time = int(datetime.now().timestamp())
        start_time = end_time - time_range

        url = f"{self.base_url}/api/alerts"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        
        alerts = []
        for alert in response.json():
            if alert.get('state') in ['alerting', 'pending']:
                alerts.append({
                    'name': alert.get('name'),
                    'state': alert.get('state'),
                    'message': alert.get('message'),
                    'evaluated_at': alert.get('evaluatedAt'),
                    'dashboard_id': alert.get('dashboardId'),
                    'panel_id': alert.get('panelId')
                })
        return alerts

    def get_dashboard_metrics(self, dashboard_id: int, panel_id: int) -> Dict[str, Any]:
        """
        Get metrics data from a specific dashboard panel
        """
        url = f"{self.base_url}/api/dashboards/uid/{dashboard_id}"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()
        
    def get_alert_by_id(self, alert_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific alert by its ID"""
        url = f"{self.base_url}/api/alerts/{alert_id}"
        response = requests.get(url, headers=self.headers)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()
    
    def get_alerts_with_filters(self, alert_filter: Optional[AlertFilter] = None) -> List[Dict[str, Any]]:
        """
        Get alerts with optional filtering
        """
        url = f"{self.base_url}/api/alerts"
        params = {}
        
        if alert_filter:
            if alert_filter.state:
                params['state'] = alert_filter.state
            if alert_filter.dashboard_id:
                params['dashboardId'] = alert_filter.dashboard_id
            if alert_filter.panel_id:
                params['panelId'] = alert_filter.panel_id
            if alert_filter.query:
                params['query'] = alert_filter.query
        
        response = requests.get(url, headers=self.headers, params=params)
        response.raise_for_status()
        return response.json()
    
    def resolve_alert(self, alert_id: int, text: str = "Resolved by system") -> bool:
        """Resolve a specific alert by its ID"""
        # First, get the alert to verify it exists and get its dashboard UID
        alert = self.get_alert_by_id(alert_id)
        if not alert:
            logger.warning(f"Alert {alert_id} not found")
            return False
            
        # Create an annotation to mark the resolution
        annotation = {
            "dashboardUID": alert.get('dashboardUid'),
            "panelId": alert.get('panelId'),
            "time": int(datetime.now().timestamp() * 1000),  # Current time in milliseconds
            "isRegion": False,
            "tags": ["alert_resolution"],
            "text": f"[System] {text}"
        }
        
        # Add the annotation
        url = f"{self.base_url}/api/annotations"
        response = requests.post(url, headers=self.headers, json=annotation)
        response.raise_for_status()
        
        # Pause the alert to prevent it from firing again
        return self.pause_alert(alert_id, True)
    
    def pause_alert(self, alert_id: int, pause: bool = True) -> bool:
        """Pause or unpause an alert"""
        url = f"{self.base_url}/api/alerts/{alert_id}/pause"
        data = {"paused": pause}
        response = requests.post(url, headers=self.headers, json=data)
        if response.status_code == 404:
            logger.warning(f"Alert {alert_id} not found")
            return False
        response.raise_for_status()
        return True
    
    def delete_alert(self, alert_id: int) -> bool:
        """Delete an alert rule"""
        url = f"{self.base_url}/api/rules/{alert_id}"
        response = requests.delete(url, headers=self.headers)
        if response.status_code == 404:
            logger.warning(f"Alert rule {alert_id} not found")
            return False
        response.raise_for_status()
        return True
    
    def bulk_resolve_alerts(self, filter_criteria: Dict[str, Any]) -> Dict[str, int]:
        """
        Resolve multiple alerts based on filter criteria
        Returns a summary of actions taken
        """
        alert_filter = AlertFilter(**filter_criteria)
        alerts = self.get_alerts_with_filters(alert_filter)
        
        results = {
            'total': len(alerts),
            'resolved': 0,
            'failed': 0,
            'errors': []
        }
        
        for alert in alerts:
            try:
                if self.resolve_alert(alert['id'], "Bulk resolution"):
                    results['resolved'] += 1
                else:
                    results['failed'] += 1
            except Exception as e:
                results['failed'] += 1
                results['errors'].append({
                    'alert_id': alert.get('id'),
                    'error': str(e)
                })
                logger.error(f"Error resolving alert {alert.get('id')}: {str(e)}")
        
        return results
