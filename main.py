from grafana_client import GrafanaClient
from llm_analyzer import LLMAnalyzer
from config import settings
import time
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class FailureDetectionSystem:
    def __init__(self):
        self.grafana_client = GrafanaClient()
        self.llm_analyzer = LLMAnalyzer()

    def monitor_systems(self):
        """
        Main monitoring loop that checks for failures
        """
        while True:
            try:
                # Get alerts from Grafana
                alerts = self.grafana_client.get_alerts()
                
                if alerts:
                    logger.info(f"Found {len(alerts)} alerts")
                    
                    # Analyze alerts using LLM
                    analysis_results = self.llm_analyzer.analyze_alerts(alerts)
                    
                    # Process analysis results
                    for result in analysis_results:
                        if self.llm_analyzer.detect_failure(result):
                            logger.warning(f"Potential failure detected: {result}")
                            # TODO: Implement alerting mechanism
                            
                else:
                    logger.info("No alerts found")
                    
            except Exception as e:
                logger.error(f"Error in monitoring loop: {str(e)}")
            
            # Wait before next check
            time.sleep(settings.MONITOR_INTERVAL)

def main():
    system = FailureDetectionSystem()
    logger.info("Starting failure detection system...")
    system.monitor_systems()

if __name__ == "__main__":
    main()
