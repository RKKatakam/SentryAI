from langchain_community.chat_models import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema import HumanMessage
from typing import Dict, List, Any, Optional
import json
import logging

# Import settings from the package
from .config import settings, MonitoringSystemType

# Set up logging
logger = logging.getLogger(__name__)

class LLMAnalyzer:
    def __init__(self):
        self.llm = ChatOpenAI(
            temperature=0.7,
            model_name=settings.llm_model,  # Using the correct attribute name from settings
            openai_api_key=settings.openai_api_key  # Ensure consistent naming
        )
        
        self.prompt_template = ChatPromptTemplate.from_template("""
        You are a system failure analyst. Analyze the following system metrics and alerts
        to determine if they indicate a potential system failure. Provide a confidence score
        between 0 and 1, where 1 is highest confidence of failure.
        
        System Data:
        {system_data}
        
        Analysis:
        1. Is this a failure? (yes/no)
        2. Confidence score: (0-1)
        3. Reasoning:
        4. Recommended actions:
        """)

    def analyze_alerts(self, alerts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Analyze a list of alerts using LLM
        """
        analysis_results = []
        
        for alert in alerts:
            prompt = self.prompt_template.format_messages(
                system_data=json.dumps(alert, indent=2)
            )
            
            response = self.llm.invoke(prompt)
            
            # Parse the response
            analysis = {
                'alert': alert,
                'analysis': response.content
            }
            analysis_results.append(analysis)
            
        return analysis_results

    def detect_failure(self, analysis: Dict[str, Any]) -> bool:
        """
        Determine if the analysis indicates a failure based on confidence score
        """
        try:
            # Extract confidence score from analysis
            score = float(analysis['analysis'].split('Confidence score: ')[1].split('\n')[0])
            return score >= settings.ALERT_THRESHOLD
        except:
            return False
