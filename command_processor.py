from typing import Dict, List, Optional, Union, Any
from datetime import datetime, timedelta
import re
from pydantic import BaseModel
from grafana_client import GrafanaClient, AlertFilter
from llm_analyzer import LLMAnalyzer
import logging
from enum import Enum, auto

class CommandType(Enum):
    QUERY_ALERTS = auto()
    RESOLVE_ALERT = auto()
    DELETE_ALERT = auto()
    BULK_RESOLVE = auto()
    HELP = auto()
    UNKNOWN = auto()

logger = logging.getLogger(__name__)

class TimeRange(BaseModel):
    start_time: datetime
    end_time: datetime

class QueryParams(BaseModel):
    command_type: CommandType = CommandType.QUERY_ALERTS
    alert_id: Optional[int] = None
    tenant_id: Optional[str] = None
    system: Optional[str] = None
    time_range: Optional[TimeRange] = None
    metrics: List[str] = []
    filters: Dict[str, Any] = {}
    force: bool = False  # For operations that require confirmation

class CommandProcessor:
    def __init__(self, grafana_client: GrafanaClient, llm_analyzer: LLMAnalyzer):
        self.grafana_client = grafana_client
        self.llm_analyzer = llm_analyzer
        
    def _determine_command_type(self, command: str) -> CommandType:
        """Determine the type of command based on keywords"""
        command_lower = command.lower()
        
        if any(word in command_lower for word in ["resolve", "close", "acknowledge"]):
            if any(word in command_lower for word in ["all", "bulk", "multiple"]):
                return CommandType.BULK_RESOLVE
            return CommandType.RESOLVE_ALERT
            
        if any(word in command_lower for word in ["delete", "remove"]):
            return CommandType.DELETE_ALERT
            
        if any(word in command_lower for word in ["help", "show commands"]):
            return CommandType.HELP
            
        if any(word in command_lower for word in ["show", "list", "get", "find"]):
            return CommandType.QUERY_ALERTS
            
        return CommandType.UNKNOWN

    def parse_command(self, command: str) -> QueryParams:
        """
        Parse a natural language command into structured query parameters
        """
        # Determine the type of command first
        command_type = self._determine_command_type(command)
        
        # Default time range: last 1 hour
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=1)
        alert_id = None
        tenant_id = None
        system = None
        metrics = []
        filters = {}
        force = False
        
        # Check for force flag (e.g., for delete operations)
        if "force" in command.lower() or "confirm" in command.lower():
            force = True
            command = command.replace("force", "").replace("confirm", "").strip()
        
        # Extract alert ID if present (e.g., "alert 12345" or "#12345")
        id_match = re.search(r"(?:alert|id|#)[: ]?(\d+)", command, re.IGNORECASE)
        if id_match:
            alert_id = int(id_match.group(1))
            command = command.replace(id_match.group(0), '').strip()
        
        # Extract time range patterns (e.g., "last 2 hours", "from 2024-01-01 to 2024-01-02")
        time_patterns = [
            (r"last (\d+) (minute|hour|day|week)s?", self._parse_relative_time),
            (r"from (.+?) to (.+?)(?:\s|$)", self._parse_absolute_time)
        ]
        
        for pattern, parser in time_patterns:
            match = re.search(pattern, command, re.IGNORECASE)
            if match:
                start_time, end_time = parser(match)
                command = command.replace(match.group(0), '').strip()
                break
        
        # Extract tenant ID (e.g., "tenant 12345" or "tenant_id: 12345")
        tenant_match = re.search(r"(?:tenant|tenant_id)[: ](\w+)", command, re.IGNORECASE)
        if tenant_match:
            tenant_id = tenant_match.group(1)
            command = command.replace(tenant_match.group(0), '').strip()
            filters['tags'] = [f'tenant={tenant_id}']
        
        # Extract system name (e.g., "system payments" or "check payments system")
        system_match = re.search(r"(?:system|check|analyze)[: ](\w+)", command, re.IGNORECASE)
        if system_match:
            system = system_match.group(1)
            command = command.replace(system_match.group(0), '').strip()
            filters['query'] = system
        
        # Extract specific metrics if mentioned
        metric_indicators = ["metrics", "show", "get", "display", "check"]
        for indicator in metric_indicators:
            if indicator in command.lower():
                # Extract words after metric indicators as potential metric names
                parts = command.lower().split(indicator, 1)
                if len(parts) > 1:
                    metrics = [m.strip() for m in re.split(r'[,\s]+', parts[1].strip()) if m.strip()]
                    if metrics:
                        filters['query'] = ' '.join(metrics)
                    break
        
        return QueryParams(
            command_type=command_type,
            alert_id=alert_id,
            tenant_id=tenant_id,
            system=system,
            time_range=TimeRange(start_time=start_time, end_time=end_time),
            metrics=metrics,
            filters=filters,
            force=force
        )
    
    def _parse_relative_time(self, match) -> tuple[datetime, datetime]:
        value = int(match.group(1))
        unit = match.group(2).lower()
        end_time = datetime.now()
        
        if unit.startswith('min'):
            start_time = end_time - timedelta(minutes=value)
        elif unit.startswith('hour'):
            start_time = end_time - timedelta(hours=value)
        elif unit.startswith('day'):
            start_time = end_time - timedelta(days=value)
        elif unit.startswith('week'):
            start_time = end_time - timedelta(weeks=value)
        else:
            start_time = end_time - timedelta(hours=1)  # Default to 1 hour
            
        return start_time, end_time
    
    def _parse_absolute_time(self, match) -> tuple[datetime, datetime]:
        try:
            start_str, end_str = match.groups()
            # Try different datetime formats
            time_formats = [
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%d %H:%M',
                '%Y-%m-%d',
                '%m/%d/%Y %H:%M:%S',
                '%m/%d/%Y %H:%M',
                '%m/%d/%Y'
            ]
            
            start_time = None
            end_time = None
            
            for fmt in time_formats:
                try:
                    start_time = datetime.strptime(start_str.strip(), fmt)
                    end_time = datetime.strptime(end_str.strip(), fmt)
                    break
                except ValueError:
                    continue
            
            if not start_time or not end_time:
                raise ValueError("Could not parse time range")
                
            return start_time, end_time
            
        except Exception as e:
            logger.warning(f"Failed to parse time range: {e}")
            end_time = datetime.now()
            return end_time - timedelta(hours=1), end_time
    
    async def _handle_query_alerts(self, params: QueryParams, command: str) -> Dict:
        """Handle alert query commands"""
        # Get relevant data based on parameters
        alerts = self.grafana_client.get_alerts(
            time_range=int((params.time_range.end_time - params.time_range.start_time).total_seconds())
        )
        
        # Apply additional filters
        if params.tenant_id:
            alerts = [a for a in alerts if str(params.tenant_id) in str(a)]
        if params.system:
            alerts = [a for a in alerts if params.system.lower() in str(a).lower()]
        
        # Analyze the alerts
        analysis_results = self.llm_analyzer.analyze_alerts(alerts)
        
        return {
            "status": "success",
            "command": command,
            "params": params.dict(),
            "alerts_found": len(alerts),
            "analysis": analysis_results,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _handle_resolve_alert(self, params: QueryParams, command: str) -> Dict:
        """Handle alert resolution commands"""
        if not params.alert_id:
            return {
                "status": "error",
                "message": "No alert ID specified. Please specify an alert ID to resolve.",
                "command": command,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        success = self.grafana_client.resolve_alert(params.alert_id, "Resolved via command")
        
        return {
            "status": "success" if success else "error",
            "message": f"Alert {params.alert_id} {'resolved' if success else 'not resolved'}",
            "alert_id": params.alert_id,
            "command": command,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _handle_delete_alert(self, params: QueryParams, command: str) -> Dict:
        """Handle alert deletion commands"""
        if not params.alert_id:
            return {
                "status": "error",
                "message": "No alert ID specified. Please specify an alert ID to delete.",
                "command": command,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        if not params.force:
            return {
                "status": "confirmation_required",
                "message": "Are you sure you want to delete this alert rule? This action cannot be undone. Add 'force' to confirm.",
                "alert_id": params.alert_id,
                "command": command,
                "suggested_command": f"{command} force"
            }
        
        success = self.grafana_client.delete_alert(params.alert_id)
        
        return {
            "status": "success" if success else "error",
            "message": f"Alert rule {params.alert_id} {'deleted' if success else 'not deleted'}",
            "alert_id": params.alert_id,
            "command": command,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _handle_bulk_resolve(self, params: QueryParams, command: str) -> Dict:
        """Handle bulk alert resolution commands"""
        if not params.force:
            return {
                "status": "confirmation_required",
                "message": "Are you sure you want to resolve multiple alerts? Add 'force' to confirm.",
                "filters": params.filters,
                "command": command,
                "suggested_command": f"{command} force"
            }
        
        results = self.grafana_client.bulk_resolve_alerts(params.filters)
        
        return {
            "status": "success",
            "message": f"Bulk resolution completed: {results['resolved']} resolved, {results['failed']} failed",
            "details": results,
            "command": command,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def _get_help_message(self) -> Dict:
        """Return help message with available commands"""
        help_text = """
        Available Commands:
        
        1. Query Alerts:
           - "show alerts for tenant 12345"
           - "list alerts in payments system"
           - "get metrics for last 2 hours"
           
        2. Resolve Alerts:
           - "resolve alert 12345"
           - "close alert #12345"
           - "acknowledge all alerts in payments system" (requires confirmation)
           
        3. Delete Alert Rules:
           - "delete alert rule 12345" (requires confirmation)
           - "remove alert rule #12345 force" (bypasses confirmation)
           
        4. Time Ranges:
           - "last 30 minutes"
           - "from 2024-01-01 to 2024-01-02"
           - "show alerts from 2 days ago to now"
        
        Add 'force' to any command to bypass confirmation prompts.
        """
        
        return {
            "status": "success",
            "help": help_text,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def process_command(self, command: str) -> Dict:
        """
        Process a natural language command and return results
        """
        try:
            # Parse the command
            params = self.parse_command(command)
            logger.info(f"Processed command with params: {params}")
            
            # Handle different command types
            if params.command_type == CommandType.QUERY_ALERTS:
                return await self._handle_query_alerts(params, command)
                
            elif params.command_type == CommandType.RESOLVE_ALERT:
                return await self._handle_resolve_alert(params, command)
                
            elif params.command_type == CommandType.DELETE_ALERT:
                return await self._handle_delete_alert(params, command)
                
            elif params.command_type == CommandType.BULK_RESOLVE:
                return await self._handle_bulk_resolve(params, command)
                
            elif params.command_type == CommandType.HELP:
                return self._get_help_message()
                
            else:
                return {
                    "status": "error",
                    "message": "Could not understand the command. Try 'help' for available commands.",
                    "command": command,
                    "timestamp": datetime.utcnow().isoformat()
                }
            
        except Exception as e:
            logger.error(f"Error processing command: {str(e)}", exc_info=True)
            return {
                "status": "error",
                "message": str(e),
                "command": command,
                "timestamp": datetime.utcnow().isoformat()
            }
