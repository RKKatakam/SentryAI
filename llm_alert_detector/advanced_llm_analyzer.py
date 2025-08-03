"""
Advanced LLM Analyzer with dynamic analysis capabilities

This module provides a dynamic analyzer that can use different LLM providers
like OpenAI and Claude for multi-step alert analysis.
"""
from typing import Dict, List, Any, Optional, Callable, Tuple, Union
from datetime import datetime, timedelta
import json
import logging
from dataclasses import dataclass, field
from enum import Enum
import asyncio

from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate
from langchain_core.messages import SystemMessage, HumanMessage
from pydantic import BaseModel, Field

from .llm_providers import get_llm_provider, LLMProviderType, LLMResponse
from .config import settings

logger = logging.getLogger(__name__)

class AnalysisStepType(str, Enum):
    TREND_ANALYSIS = "trend_analysis"
    ANOMALY_DETECTION = "anomaly_detection"
    ROOT_CAUSE = "root_cause"
    REMEDIATION = "remediation"
    CORRELATION = "correlation"
    CONTEXT_GATHERING = "context_gathering"

@dataclass
class AnalysisStep:
    step_type: AnalysisStepType
    result: Any
    confidence: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

class DynamicLLMAnalyzer:
    """
    Advanced LLM analyzer with dynamic analysis capabilities.
    Supports multi-step reasoning, self-improving feedback, and works with
    multiple LLM providers like OpenAI and Claude.
    """
    
    def __init__(
        self, 
        model_name: str = None, 
        temperature: float = 0.7,
        provider: Union[str, LLMProviderType] = None,
        **provider_kwargs
    ):
        """
        Initialize the dynamic analyzer.
        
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
        
        self.analysis_history: List[Dict] = []
        self.feedback_loop: List[Dict] = []
        self.prompt_templates = self._initialize_prompt_templates()
        
    def _initialize_prompt_templates(self) -> Dict[str, ChatPromptTemplate]:
        """Initialize dynamic prompt templates for different analysis types"""
        return {
            "initial_analysis": ChatPromptTemplate.from_messages([
                SystemMessage(content="""You are an AI system monitoring analyst. Analyze the following alert and 
                determine the appropriate analysis steps. Consider the alert context, historical data, and system state.
                
                Available analysis steps:
                - trend_analysis: Analyze metric trends over time
                - anomaly_detection: Detect anomalies in metrics
                - root_cause: Determine potential root causes
                - remediation: Suggest remediation actions
                - correlation: Find related alerts/events
                - context_gathering: Collect additional context
                
                Respond with a JSON object containing:
                {
                    "next_steps": ["step1", "step2", ...],
                    "confidence": 0.0-1.0,
                    "reasoning": "Why these steps were chosen"
                }
                """),
                HumanMessagePromptTemplate.from_template("""
                Alert Details:
                {alert_details}
                
                Historical Context (last 24h):
                {historical_context}
                
                System State:
                {system_state}
                """)
            ]),
            "trend_analysis": self._create_step_template("trend analysis"),
            "anomaly_detection": self._create_step_template("anomaly detection"),
            "root_cause": self._create_step_template("root cause analysis"),
            "remediation": self._create_step_template("remediation suggestions"),
            "correlation": self._create_step_template("alert correlation"),
            "context_gathering": self._create_step_template("context gathering")
        }
    
    def _create_step_template(self, step_name: str) -> ChatPromptTemplate:
        """Create a standard template for analysis steps"""
        return ChatPromptTemplate.from_messages([
            SystemMessage(content=f"""You are performing {step_name} for a system alert. 
            Be thorough and consider all available context."""),
            HumanMessagePromptTemplate.from_template("""
            Alert Details:
            {alert_details}
            
            Additional Context:
            {context}
            
            Previous Analysis Steps:
            {previous_steps}
            
            Provide your analysis in the following JSON format:
            {{
                "analysis": "Detailed analysis",
                "confidence": 0.0-1.0,
                "next_steps": ["suggested_next_step1", ...],
                "metadata": {{}}
            }}
            """)
        ])
    
    async def analyze_alert(self, alert: Dict, historical_context: Dict = None, 
                          system_state: Dict = None) -> Dict:
        """
        Perform dynamic, multi-step analysis of an alert
        """
        # Initialize analysis context
        context = {
            "alert": alert,
            "historical": historical_context or {},
            "system_state": system_state or {},
            "steps_taken": [],
            "results": {}
        }
        
        # Get initial analysis steps
        initial_steps = await self._get_initial_steps(alert, historical_context, system_state)
        pending_steps = initial_steps["next_steps"]
        
        # Execute analysis steps
        while pending_steps:
            step = pending_steps.pop(0)
            logger.info(f"Executing analysis step: {step}")
            
            try:
                if step == AnalysisStepType.TREND_ANALYSIS:
                    result = await self._analyze_trends(alert, context)
                elif step == AnalysisStepType.ANOMALY_DETECTION:
                    result = await self._detect_anomalies(alert, context)
                elif step == AnalysisStepType.ROOT_CAUSE:
                    result = await self._analyze_root_cause(alert, context)
                elif step == AnalysisStepType.REMEDIATION:
                    result = await self._suggest_remediation(alert, context)
                elif step == AnalysisStepType.CORRELATION:
                    result = await self._correlate_alerts(alert, context)
                elif step == AnalysisStepType.CONTEXT_GATHERING:
                    result = await self._gather_context(alert, context)
                else:
                    logger.warning(f"Unknown analysis step: {step}")
                    continue
                
                # Update context with step results
                context["steps_taken"].append(step)
                context["results"][step] = result
                
                # Add any new steps suggested by this analysis
                if "next_steps" in result:
                    pending_steps.extend(s for s in result["next_steps"] 
                                       if s not in context["steps_taken"] and s not in pending_steps)
                
            except Exception as e:
                logger.error(f"Error in analysis step {step}: {str(e)}", exc_info=True)
        
        # Generate final analysis
        final_analysis = await self._generate_final_analysis(context)
        self.analysis_history.append({
            "timestamp": datetime.utcnow().isoformat(),
            "alert": alert,
            "analysis": final_analysis,
            "context": context
        })
        
        return final_analysis
    
    async def _get_initial_steps(self, alert: Dict, historical_context: Dict, 
                               system_state: Dict) -> Dict:
        """Determine initial analysis steps based on alert and context"""
        # Format the prompt
        prompt = self.prompt_templates["initial_analysis"].format_messages(
            alert_details=json.dumps(alert, indent=2),
            historical_context=json.dumps(historical_context or {}, indent=2),
            system_state=json.dumps(system_state or {}, indent=2)
        )
        
        # Convert to provider-agnostic message format
        messages = []
        for msg in prompt:
            if isinstance(msg, SystemMessage):
                messages.append({"role": "system", "content": msg.content})
            elif isinstance(msg, HumanMessage):
                messages.append({"role": "user", "content": msg.content})
            else:
                messages.append({"role": "user", "content": str(msg)})
        
        # Get response from the provider
        response = await self.llm.generate(messages)
        
        # Parse the response
        try:
            return json.loads(response.content)
        except json.JSONDecodeError:
            # Fallback to a default set of steps if JSON parsing fails
            logger.warning("Failed to parse initial steps, using defaults")
            return {
                "next_steps": [
                    "trend_analysis",
                    "anomaly_detection",
                    "root_cause"
                ],
                "confidence": 0.8,
                "reasoning": "Standard analysis steps selected by default"
            }
    
    async def _analyze_trends(self, alert: Dict, context: Dict) -> Dict:
        """Perform trend analysis on alert metrics"""
        # Implementation would use historical data to identify trends
        # This is a simplified example
        return {
            "analysis": "Trend analysis results",
            "confidence": 0.8,
            "next_steps": [AnalysisStepType.ROOT_CAUSE],
            "metadata": {}
        }
    
    async def _detect_anomalies(self, alert: Dict, context: Dict) -> Dict:
        """Detect anomalies in alert metrics"""
        # Implementation would compare current metrics to historical baselines
        return {
            "analysis": "Anomaly detection results",
            "confidence": 0.75,
            "next_steps": [AnalysisStepType.CORRELATION],
            "metadata": {}
        }
    
    async def _analyze_root_cause(self, alert: Dict, context: Dict) -> Dict:
        """Determine potential root causes"""
        # Implementation would analyze patterns and correlations
        return {
            "analysis": "Root cause analysis results",
            "confidence": 0.7,
            "next_steps": [AnalysisStepType.REMEDIATION],
            "metadata": {}
        }
    
    async def _suggest_remediation(self, alert: Dict, context: Dict) -> Dict:
        """Suggest remediation actions"""
        # Implementation would generate specific remediation steps
        return {
            "analysis": "Remediation suggestions",
            "confidence": 0.85,
            "next_steps": [],
            "metadata": {
                "actions": ["Action 1", "Action 2"]
            }
        }
    
    async def _correlate_alerts(self, alert: Dict, context: Dict) -> Dict:
        """Find related alerts and events"""
        # Implementation would search for related alerts
        return {
            "analysis": "Alert correlation results",
            "confidence": 0.65,
            "next_steps": [AnalysisStepType.ROOT_CAUSE],
            "metadata": {}
        }
    
    async def _gather_context(self, alert: Dict, context: Dict) -> Dict:
        """Gather additional context for analysis"""
        # Implementation would fetch additional system/application context
        return {
            "analysis": "Additional context gathered",
            "confidence": 0.9,
            "next_steps": [AnalysisStepType.TREND_ANALYSIS, AnalysisStepType.ANOMALY_DETECTION],
            "metadata": {}
        }
    
    async def _generate_final_analysis(self, context: Dict) -> Dict:
        """Generate final analysis summary"""
        # Implementation would compile results into a coherent summary
        return {
            "summary": "Comprehensive analysis of the alert",
            "confidence": 0.8,
            "recommendations": ["Recommendation 1", "Recommendation 2"],
            "root_cause": "Identified root cause",
            "related_incidents": ["Incident 1", "Incident 2"]
        }
    
    async def add_feedback(self, alert_id: str, feedback: Dict) -> None:
        """Add feedback to improve future analyses"""
        self.feedback_loop.append({
            "timestamp": datetime.utcnow().isoformat(),
            "alert_id": alert_id,
            "feedback": feedback
        })
        # TODO: Implement feedback processing to improve future analyses
    
    async def interactive_analysis(self, alert: Dict) -> Dict:
        """Conduct interactive analysis with the LLM"""
        # Implementation would handle back-and-forth with user/analyst
        pass
