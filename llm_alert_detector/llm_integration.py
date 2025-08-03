"""
LLM Integration Layer

This module provides advanced LLM integration for the alert detection system,
including dynamic analysis, multi-step reasoning, and interactive capabilities.
Supports multiple LLM providers like OpenAI and Claude.
"""
from typing import Dict, List, Any, Optional, AsyncGenerator, Union
import json
import logging
from datetime import datetime, timedelta, timezone
import asyncio

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from pydantic import BaseModel, Field

from .advanced_llm_analyzer import DynamicLLMAnalyzer, AnalysisStepType
from .llm_providers import get_llm_provider, LLMProviderType, LLMResponse
from .models import Alert, AlertSeverity
from .config import settings

logger = logging.getLogger(__name__)

class AnalysisContext(BaseModel):
    """Context for LLM analysis"""
    alert: Dict[str, Any]
    historical_alerts: List[Dict[str, Any]] = Field(default_factory=list)
    metrics: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
    system_state: Dict[str, Any] = Field(default_factory=dict)
    previous_analyses: List[Dict[str, Any]] = Field(default_factory=list)
    conversation_history: List[Dict[str, str]] = Field(default_factory=list)

class LLMIntegration:
    """
    Advanced LLM integration for alert analysis and processing.
    
    Features:
    - Supports multiple LLM providers (OpenAI, Claude, etc.)
    - Dynamic prompt engineering
    - Multi-step reasoning
    - Interactive analysis
    - Self-improving feedback loops
    - Context-aware processing
    """
    
    def __init__(
        self, 
        model_name: str = None, 
        temperature: float = 0.7, 
        provider: Union[str, LLMProviderType] = None,
        **provider_kwargs
    ):
        """
        Initialize the LLM integration.
        
        Args:
            model_name: Name of the model to use
            temperature: Temperature for sampling (0.0 to 1.0)
            provider: LLM provider to use ('openai' or 'claude')
            **provider_kwargs: Additional provider-specific arguments
        """
        self.model_name = model_name or settings.llm_model
        self.temperature = temperature
        self.provider_type = provider or settings.llm_provider or "openai"
        
        # Initialize the LLM provider
        self.llm = get_llm_provider(
            provider=self.provider_type,
            model_name=self.model_name,
            temperature=self.temperature,
            **provider_kwargs
        )
        
        # Initialize the dynamic analyzer with the same provider
        self.dynamic_analyzer = DynamicLLMAnalyzer(
            model_name=self.model_name,
            temperature=self.temperature,
            provider=self.provider_type,
            **provider_kwargs
        )
        
        self.conversation_histories: Dict[str, List[Dict]] = {}
        
    async def analyze_alert(self, alert: Alert, context: Optional[Dict] = None) -> Dict:
        """
        Analyze an alert with advanced LLM capabilities.
        
        Args:
            alert: The alert to analyze
            context: Additional context for the analysis
            
        Returns:
            Dict containing analysis results
        """
        # Convert alert to dict if it's a Pydantic model
        alert_dict = alert.dict() if hasattr(alert, 'dict') else alert
        
        # Initialize context if not provided
        if context is None:
            context = {
                "historical_alerts": [],
                "metrics": {},
                "system_state": {}
            }
            
        # Perform dynamic analysis
        analysis = await self.dynamic_analyzer.analyze_alert(
            alert=alert_dict,
            historical_context=context.get("historical_alerts", []),
            system_state=context.get("system_state", {})
        )
        
        return analysis
    
    async def start_interactive_session(self, alert: Alert, session_id: str = None) -> str:
        """Start an interactive analysis session.
        
        Args:
            alert: The alert to analyze
            session_id: Optional session ID to resume
            
        Returns:
            Session ID for the interactive session
        """
        if session_id is None:
            session_id = f"session_{int(datetime.now(timezone.utc).timestamp())}"
            
        # Convert alert to dict using the to_dict() method if available
        if hasattr(alert, 'to_dict') and callable(alert.to_dict):
            alert_dict = alert.to_dict()
        elif hasattr(alert, 'dict'):  # For Pydantic v1
            alert_dict = alert.dict()
        elif hasattr(alert, 'model_dump'):  # For Pydantic v2
            alert_dict = alert.model_dump()
        else:
            # Fallback to vars() or __dict__
            alert_dict = vars(alert) if hasattr(alert, '__dict__') else dict(alert)
            
            # Convert any non-serializable fields to strings
            for key, value in list(alert_dict.items()):
                if isinstance(value, (datetime, timedelta)):
                    alert_dict[key] = value.isoformat()
                elif hasattr(value, 'value'):  # Handle Enums
                    alert_dict[key] = value.value
                elif hasattr(value, '__dict__'):
                    alert_dict[key] = str(value)
                    
        # Ensure metadata is properly serialized
        if 'metadata' in alert_dict and isinstance(alert_dict['metadata'], dict):
            metadata = alert_dict['metadata']
            for k, v in list(metadata.items()):
                if isinstance(v, (datetime, timedelta)):
                    metadata[k] = v.isoformat()
                elif hasattr(v, 'value'):  # Handle Enums
                    metadata[k] = v.value
                elif not isinstance(v, (str, int, float, bool, type(None))):
                    metadata[k] = str(v)
        
        # Initialize session
        self.conversation_histories[session_id] = [
            {
                "role": "system",
                "content": """You are an AI assistant helping analyze system alerts. 
                You can help investigate issues, suggest root causes, and recommend actions.
                Be concise and focus on actionable insights."""
            },
            {
                "role": "user",
                "content": f"Analyze this alert:\n{json.dumps(alert_dict, indent=2, default=str)}"
            }
        ]
        
        return session_id
    
    async def process_interaction(self, session_id: str, user_input: str) -> str:
        """
        Process user input in an interactive session.
        
        Args:
            session_id: The session ID
            user_input: User's message or command
            
        Returns:
            AI's response
        """
        if session_id not in self.conversation_histories:
            raise ValueError(f"Session {session_id} not found")
            
        # Add user message to history
        self.conversation_histories[session_id].append({
            "role": "user",
            "content": user_input
        })
        
        try:
            # Convert to provider-agnostic message format
            messages = []
            for msg in self.conversation_histories[session_id]:
                messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            # Get AI response using the provider
            response = await self.llm.generate(messages)
            ai_response = response.content
            
            # Add AI response to history
            self.conversation_histories[session_id].append({
                "role": "assistant",
                "content": ai_response
            })
            
            return ai_response
            
        except Exception as e:
            logger.error(f"Error in process_interaction: {str(e)}")
            # Return a helpful error message
            error_msg = f"I encountered an error processing your request: {str(e)}"
            self.conversation_histories[session_id].append({
                "role": "assistant",
                "content": error_msg
            })
            return error_msg
    
    async def generate_remediation_playbook(self, alert: Alert, context: Dict = None) -> Dict:
        """
        Generate a remediation playbook for an alert.
        
        Args:
            alert: The alert to remediate
            context: Additional context
            
        Returns:
            Dict containing remediation steps
        """
        # Convert alert to dict using the to_dict() method if available
        if hasattr(alert, 'to_dict') and callable(alert.to_dict):
            alert_dict = alert.to_dict()
        elif hasattr(alert, 'dict'):  # For Pydantic v1
            alert_dict = alert.dict()
        elif hasattr(alert, 'model_dump'):  # For Pydantic v2
            alert_dict = alert.model_dump()
        else:
            # Fallback to vars() or __dict__
            alert_dict = vars(alert) if hasattr(alert, '__dict__') else dict(alert)
            
            # Convert any non-serializable fields to strings
            for key, value in list(alert_dict.items()):
                if isinstance(value, (datetime, timedelta)):
                    alert_dict[key] = value.isoformat()
                elif hasattr(value, 'value'):  # Handle Enums
                    alert_dict[key] = value.value
                elif hasattr(value, '__dict__'):
                    alert_dict[key] = str(value)
                    
        # Ensure metadata is properly serialized
        if 'metadata' in alert_dict and isinstance(alert_dict['metadata'], dict):
            metadata = alert_dict['metadata']
            for k, v in list(metadata.items()):
                if isinstance(v, (datetime, timedelta)):
                    metadata[k] = v.isoformat()
                elif hasattr(v, 'value'):  # Handle Enums
                    metadata[k] = v.value
                elif not isinstance(v, (str, int, float, bool, type(None))):
                    metadata[k] = str(v)
            
        # Prepare context with proper serialization
        safe_context = {}
        if context:
            for k, v in context.items():
                if isinstance(v, (str, int, float, bool, type(None))):
                    safe_context[k] = v
                elif hasattr(v, 'value'):  # Handle Enums
                    safe_context[k] = v.value
                elif hasattr(v, 'isoformat'):  # Handle datetime
                    safe_context[k] = v.isoformat()
                else:
                    safe_context[k] = str(v)
        
        # Create messages in the provider-agnostic format
        messages = [
            {
                "role": "system",
                "content": """You are a senior site reliability engineer. 
                Create a detailed remediation playbook for the given alert."""
            },
            {
                "role": "user",
                "content": f"""
                Alert Details:
                {json.dumps(alert_dict, indent=2, default=str)}
                
                Context:
                {json.dumps(safe_context, indent=2, default=str)}
                
                Create a remediation playbook with the following sections:
                1. Immediate Actions
                2. Root Cause Analysis
                3. Mitigation Steps
                4. Long-term Prevention
                5. Verification Steps
                
                Format the response as a JSON object with these sections.
                """
            }
        ]
        
        # Get response from the provider
        response = await self.llm.generate(messages)
        
        # First try to parse as JSON
        try:
            # Try to find JSON in the response (in case there's extra text)
            content = response.content.strip()
            
            # Try to find JSON object or array in the response
            json_start = content.find('{')
            if json_start == -1:
                json_start = content.find('[')
                
            if json_start != -1:
                json_str = content[json_start:]
                # Find matching closing brace/bracket
                stack = []
                in_string = False
                escape = False
                
                for i, char in enumerate(json_str):
                    if char == '"' and not escape:
                        in_string = not in_string
                    elif char in '{[' and not in_string:
                        stack.append(char)
                    elif char in '}]' and not in_string:
                        if not stack:
                            break
                        stack.pop()
                        if not stack:  # Found matching closing brace/bracket
                            json_str = json_str[:i+1]
                            break
                    escape = char == '\\' and not escape
                
                # Try to parse the extracted JSON
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    pass  # Will fall through to text parsing
            
            # If no JSON found or parsing failed, try parsing the entire content
            return json.loads(content)
            
        except json.JSONDecodeError as e:
            logger.warning(f"Response is not valid JSON, treating as plain text: {e}")
            # If not valid JSON, format as a text response
            return {
                "title": "Remediation Playbook",
                "description": "The following remediation steps were generated:",
                "steps": [{"step": i+1, "action": step.strip()} 
                         for i, step in enumerate(response.content.split('\n')) if step.strip()],
                "raw_response": response.content
            }
    
    async def analyze_metric_anomalies(self, metric_data: List[Dict], 
                                     alert: Optional[Alert] = None) -> Dict:
        """
        Analyze metric anomalies using time series analysis and LLM.
        
        Args:
            metric_data: List of metric data points with 'timestamp' and 'value' keys
            alert: Optional associated alert
            
        Returns:
            Analysis of metric anomalies with time series insights
        """
        from .historical_analyzer import HistoricalAnalyzer, TrendDirection, AnomalyType
        import pandas as pd
        from datetime import datetime, timezone
        
        # Initialize historical analyzer
        analyzer = HistoricalAnalyzer(
            history_window=timedelta(days=7),  # 1 week of history
            min_data_points=10,
            anomaly_threshold=3.0,  # 3 standard deviations
            trend_confidence=0.9    # 90% confidence
        )
        
        # Prepare and validate metric data
        metric_name = "custom_metric"
        valid_data = []
        
        for point in metric_data:
            try:
                # Ensure we have required fields
                if not all(k in point for k in ['timestamp', 'value']):
                    logger.warning(f"Skipping point missing required fields: {point}")
                    continue
                    
                # Parse timestamp if it's a string
                timestamp = point['timestamp']
                if isinstance(timestamp, str):
                    timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                elif not isinstance(timestamp, datetime):
                    logger.warning(f"Invalid timestamp format: {timestamp}")
                    continue
                    
                # Ensure timezone-aware datetime
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)
                    
                # Add to historical analyzer
                analyzer.add_metric_data(metric_name, timestamp, float(point['value']))
                valid_data.append(point)
                
            except (ValueError, TypeError) as e:
                logger.warning(f"Error processing data point {point}: {e}")
        
        if not valid_data:
            return {"error": "No valid metric data points provided"}
        
        # Perform time series analysis
        analysis_results = {
            "summary": {
                "data_points_processed": len(valid_data),
                "time_range": {
                    "start": min(p['timestamp'] for p in valid_data),
                    "end": max(p['timestamp'] for p in valid_data)
                },
                "value_range": {
                    "min": min(p['value'] for p in valid_data),
                    "max": max(p['value'] for p in valid_data),
                    "mean": sum(p['value'] for p in valid_data) / len(valid_data)
                }
            },
            "time_series_analysis": {}
        }
        
        # Add trend analysis
        try:
            trend = analyzer.detect_trends(metric_name)
            if trend:
                analysis_results["time_series_analysis"]["trend"] = {
                    "direction": trend.direction.value,
                    "strength": trend.strength,
                    "confidence": trend.confidence,
                    "slope": trend.slope
                }
        except Exception as e:
            logger.error(f"Error in trend analysis: {e}")
            analysis_results["time_series_analysis"]["trend_error"] = str(e)
        
        # Add anomaly detection
        try:
            anomalies = analyzer.detect_anomalies(metric_name)
            if anomalies:
                analysis_results["time_series_analysis"]["anomalies"] = [{
                    "timestamp": a.timestamp.isoformat(),
                    "value": a.value,
                    "expected_value": a.expected_value,
                    "deviation": a.deviation,
                    "type": a.anomaly_type.value,
                    "confidence": a.confidence
                } for a in anomalies]
        except Exception as e:
            logger.error(f"Error in anomaly detection: {e}")
            analysis_results["time_series_analysis"]["anomaly_error"] = str(e)
        
        # Add seasonality analysis
        try:
            seasonality = analyzer.analyze_seasonality(metric_name)
            if seasonality:
                analysis_results["time_series_analysis"]["seasonality"] = {
                    "periods": seasonality.get("periods", []),
                    "strength": seasonality.get("strength"),
                    "is_seasonal": seasonality.get("is_seasonal", False)
                }
        except Exception as e:
            logger.error(f"Error in seasonality analysis: {e}")
            analysis_results["time_series_analysis"]["seasonality_error"] = str(e)
        
        # Prepare alert context if provided
        alert_context = ""
        if alert:
            try:
                if hasattr(alert, 'dict'):
                    alert_dict = alert.dict()
                elif hasattr(alert, 'model_dump'):  # For Pydantic v2
                    alert_dict = alert.model_dump()
                else:
                    alert_dict = dict(alert)
                
                # Ensure all values are JSON serializable
                for key, value in list(alert_dict.items()):
                    if not isinstance(value, (str, int, float, bool, type(None))):
                        alert_dict[key] = str(value)
                
                alert_context = f"""
                Associated Alert:
                {json.dumps(alert_dict, indent=2, default=str)}
                """
            except Exception as e:
                logger.error(f"Error processing alert context: {e}")
        
        # Prepare data for LLM analysis
        safe_metric_data = []
        for point in valid_data:
            safe_point = {
                'timestamp': point['timestamp'].isoformat() if hasattr(point['timestamp'], 'isoformat') else str(point['timestamp']),
                'value': point['value']
            }
            safe_metric_data.append(safe_point)
        
        # Create messages for LLM analysis
        messages = [
            {
                "role": "system",
                "content": """You are a monitoring expert analyzing time series metric data. 
                You will be provided with raw metric data and time series analysis results.
                Provide a detailed analysis including:
                1. Trend analysis and its implications
                2. Detected anomalies and their significance
                3. Seasonality patterns
                4. Potential root causes
                5. Recommended actions
                
                Format your response as a JSON object with these sections.
                """
            },
            {
                "role": "user",
                "content": f"""
                Time Series Analysis Results:
                {json.dumps(analysis_results, indent=2, default=str)}
                
                Raw Metric Data (sample of first 100 points):
                {json.dumps(safe_metric_data[:100], indent=2, default=str)}
                
                {alert_context}
                
                Please provide a detailed analysis of this time series data.
                """
            }
        ]
        
        # Get response from the provider
        try:
            response = await self.llm.generate(messages)
            
            # Parse the LLM response
            try:
                llm_analysis = json.loads(response.content)
                analysis_results["llm_analysis"] = llm_analysis
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM analysis JSON: {e}")
                analysis_results["llm_analysis"] = {
                    "error": "Failed to parse LLM analysis",
                    "raw_response": response.content
                }
                
        except Exception as e:
            logger.error(f"Error getting LLM analysis: {e}")
            analysis_results["llm_analysis_error"] = str(e)
        
        return analysis_results
    
    async def correlate_events(self, events: List[Dict]) -> Dict:
        """
        Correlate multiple events/alerts using LLM.
        
        Args:
            events: List of events/alerts to correlate
            
        Returns:
            Correlation analysis
        """
        prompt = ChatPromptTemplate.from_messages([
            SystemMessage(content="""You are an expert at correlating system events and alerts. 
            Find relationships and patterns in the following events."""),
            HumanMessagePromptTemplate.from_template("""
            Events to correlate:
            {events}
            
            Analyze and provide:
            1. Event relationships
            2. Potential root cause
            3. Impact analysis
            4. Recommended next steps
            
            Format the response as a JSON object.
            """)
        ])
        
        messages = prompt.format_messages(
            events=json.dumps(events, indent=2)
        )
        
        response = await self.llm.agenerate([messages])
        return json.loads(response.generations[0][0].text)
    
    async def generate_incident_report(self, alert: Alert, analysis: Dict) -> str:
        """
        Generate a human-readable incident report.
        
        Args:
            alert: The alert that triggered the incident
            analysis: Analysis results
            
        Returns:
            Formatted incident report
        """
        prompt = ChatPromptTemplate.from_messages([
            SystemMessage(content="""You are a technical writer creating incident reports.
            Write a clear, concise, and professional report."""),
            HumanMessagePromptTemplate.from_template("""
            Alert Details:
            {alert_details}
            
            Analysis Results:
            {analysis}
            
            Create an incident report with the following sections:
            1. Executive Summary
            2. Incident Details
            3. Root Cause Analysis
            4. Impact Assessment
            5. Resolution
            6. Lessons Learned
            7. Action Items
            
            Use markdown formatting with appropriate headers.
            """)
        ])
        
        messages = prompt.format_messages(
            alert_details=json.dumps(alert.dict() if hasattr(alert, 'dict') else alert, indent=2),
            analysis=json.dumps(analysis, indent=2)
        )
        
        response = await self.llm.agenerate([messages])
        return response.generations[0][0].text
