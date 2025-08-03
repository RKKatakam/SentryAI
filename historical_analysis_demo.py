#!/usr/bin/env python3
"""
Historical Analysis and Trend Detection Demo

This script demonstrates the historical analysis and trend detection capabilities
of the LLM-based alert detection system.
"""

import os
import sys
import time
import random
import asyncio
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any, Union
import json
from pprint import pprint

# Add the project root to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from llm_alert_detector.historical_analyzer import (
    HistoricalAnalyzer, 
    TrendAnalysisResult, 
    Anomaly, 
    TrendDirection,
    AnomalyType
)
from llm_alert_detector.models import (
    Alert, 
    Metric, 
    MonitoringSystemType, 
    AlertSeverity,
    SystemConfig
)
from llm_alert_detector.config import Settings

# Configure logging
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('historical_analysis_demo.log')
    ]
)
logger = logging.getLogger(__name__)

# ANSI color codes for pretty printing
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(text: str) -> None:
    """Print a formatted header."""
    print(f"\n{Colors.HEADER}{'='*80}{Colors.ENDC}")
    print(f"{Colors.HEADER}{' '*((80-len(text))//2)}{text}{' '*((80-len(text)+1)//2)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{'='*80}{Colors.ENDC}")

def print_section(text: str) -> None:
    """Print a section header."""
    print(f"\n{Colors.OKBLUE}=== {text} ==={Colors.ENDC}")

def print_success(text: str) -> None:
    """Print a success message."""
    print(f"{Colors.OKGREEN}✓ {text}{Colors.ENDC}")

def print_warning(text: str) -> None:
    """Print a warning message."""
    print(f"{Colors.WARNING}⚠ {text}{Colors.ENDC}")

def print_error(text: str) -> None:
    """Print an error message."""
    print(f"{Colors.FAIL}✗ {text}{Colors.ENDC}")

def generate_sample_metric_data(
    metric_name: str, 
    start_time: datetime, 
    end_time: datetime, 
    interval_seconds: int = 300,
    base_value: float = 100.0,
    trend_slope: float = 0.0,
    seasonality_amplitude: float = 0.0,
    anomaly_prob: float = 0.05,
    anomaly_magnitude: float = 3.0
) -> List[Tuple[datetime, float]]:
    """
    Generate sample time series data with optional trends, seasonality, and anomalies.
    
    Args:
        metric_name: Name of the metric
        start_time: Start time for the data
        end_time: End time for the data
        interval_seconds: Time between data points in seconds
        base_value: Base value for the metric
        trend_slope: Slope of the trend (units per second)
        seasonality_amplitude: Amplitude of seasonal variation
        anomaly_prob: Probability of an anomaly at each point
        anomaly_magnitude: Magnitude of anomalies in standard deviations
        
    Returns:
        List of (timestamp, value) tuples
    """
    data = []
    current_time = start_time
    
    # Calculate total duration in seconds
    total_seconds = (end_time - start_time).total_seconds()
    
    while current_time <= end_time:
        # Calculate time elapsed as a fraction of total duration
        t = (current_time - start_time).total_seconds()
        
        # Base value with linear trend
        value = base_value + (trend_slope * t)
        
        # Add seasonality (daily and weekly)
        if seasonality_amplitude > 0:
            # Daily seasonality (24-hour cycle)
            daily_phase = (t % 86400) / 86400 * 2 * 3.14159
            daily_effect = seasonality_amplitude * base_value * 0.5 * (1 + math.sin(daily_phase))
            
            # Weekly seasonality (7-day cycle)
            weekly_phase = (t % 604800) / 604800 * 2 * 3.14159
            weekly_effect = seasonality_amplitude * base_value * 0.3 * (1 + math.sin(weekly_phase))
            
            value += daily_effect + weekly_effect
        
        # Add some random noise
        noise = random.gauss(0, base_value * 0.05)  # 5% noise
        value += noise
        
        # Occasionally add an anomaly
        if random.random() < anomaly_prob:
            anomaly_type = random.choice(['spike', 'dip'])
            if anomaly_type == 'spike':
                value += anomaly_magnitude * base_value * 0.2 * (1 + random.random())
            else:
                value -= anomaly_magnitude * base_value * 0.2 * (1 + random.random())
                value = max(0, value)  # Don't go below zero
        
        data.append((current_time, value))
        current_time += timedelta(seconds=interval_seconds)
    
    return data

class HistoricalAnalysisDemo:
    """Demonstrates historical analysis and trend detection features."""
    
    def __init__(self):
        """Initialize the demo."""
        self.settings = Settings()
        self.historical_analyzer = HistoricalAnalyzer(
            history_window=timedelta(days=30),
            min_data_points=10,
            anomaly_threshold=3.0,
            trend_confidence=0.8
        )
        self.mcp_server = None
        self.metrics = {}
        self.alerts = []
    
    async def run_demo(self):
        """Run the demo."""
        try:
            print_header("LLM-Based Alert Detection System - Historical Analysis Demo")
            
            # Generate sample data
            await self.generate_sample_data()
            
            # Run demonstrations
            await self.demo_trend_detection()
            await self.demo_anomaly_detection()
            await self.demo_seasonality_analysis()
            await self.demo_alert_pattern_detection()
            await self.demo_integrated_analysis()
            
            print_header("Demo Completed Successfully!")
            
        except Exception as e:
            logger.exception("Error in demo:")
            print_error(f"Demo failed: {str(e)}")
    
    async def generate_sample_data(self):
        """Generate sample metrics and alerts for the demo."""
        print_section("Generating Sample Data")
        
        # Define time range (last 7 days)
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=7)
        
        # Generate different types of metrics
        self.metrics = {
            # CPU metrics with different patterns
            'cpu.usage': generate_sample_metric_data(
                'cpu.usage', start_time, end_time,
                base_value=30.0,  # 30% average CPU usage
                trend_slope=0.0001,  # Slight upward trend
                seasonality_amplitude=0.3,  # Moderate daily pattern
                anomaly_prob=0.02  # 2% chance of anomaly
            ),
            'memory.usage': generate_sample_metric_data(
                'memory.usage', start_time, end_time,
                base_value=60.0,  # 60% average memory usage
                trend_slope=0.0002,  # Upward trend (memory leak?)
                seasonality_amplitude=0.1,  # Mild daily pattern
                anomaly_prob=0.01  # 1% chance of anomaly
            ),
            # Network metrics
            'network.throughput': generate_sample_metric_data(
                'network.throughput', start_time, end_time,
                base_value=500.0,  # 500 MB/s
                trend_slope=0.0,  # No trend
                seasonality_amplitude=0.5,  # Strong daily pattern
                anomaly_prob=0.03  # 3% chance of anomaly
            ),
            # Application metrics
            'app.response_time': generate_sample_metric_data(
                'app.response_time', start_time, end_time,
                base_value=150.0,  # 150ms
                trend_slope=0.00005,  # Very slight upward trend
                seasonality_amplitude=0.4,  # Moderate daily pattern
                anomaly_prob=0.04  # 4% chance of anomaly
            ),
            'app.error_rate': generate_sample_metric_data(
                'app.error_rate', start_time, end_time,
                base_value=0.5,  # 0.5% error rate
                trend_slope=0.00002,  # Very slight upward trend
                seasonality_amplitude=0.2,  # Mild daily pattern
                anomaly_prob=0.01  # 1% chance of anomaly
            )
        }
        
        # Generate sample alerts
        self.alerts = self._generate_sample_alerts(start_time, end_time)
        
        # Add data to historical analyzer
        for metric_name, data_points in self.metrics.items():
            for ts, value in data_points:
                self.historical_analyzer.add_metric_data(metric_name, ts, value)
        
        for alert in self.alerts:
            self.historical_analyzer.add_alert(alert)
        
        print_success(f"Generated {sum(len(d) for d in self.metrics.values())} metric data points and {len(self.alerts)} alerts")
    
    def _generate_sample_alerts(self, start_time: datetime, end_time: datetime) -> List[Dict]:
        """Generate sample alerts for the demo."""
        alerts = []
        alert_id = 1
        
        # Define alert types with different patterns
        alert_types = [
            {
                'name': 'High CPU Usage',
                'severity': AlertSeverity.WARNING,
                'metric': 'cpu.usage',
                'threshold': 80.0,
                'probability': 0.01,  # 1% chance per data point
                'duration': timedelta(minutes=5)
            },
            {
                'name': 'Memory Leak Detected',
                'severity': AlertSeverity.CRITICAL,
                'metric': 'memory.usage',
                'threshold': 90.0,
                'probability': 0.005,  # 0.5% chance per data point
                'duration': timedelta(minutes=15)
            },
            {
                'name': 'Network Latency Spike',
                'severity': AlertSeverity.ERROR,
                'metric': 'app.response_time',
                'threshold': 1000.0,  # 1 second
                'probability': 0.003,  # 0.3% chance per data point
                'duration': timedelta(minutes=2)
            },
            {
                'name': 'High Error Rate',
                'severity': AlertSeverity.ERROR,
                'metric': 'app.error_rate',
                'threshold': 5.0,  # 5% error rate
                'probability': 0.002,  # 0.2% chance per data point
                'duration': timedelta(minutes=10)
            }
        ]
        
        # Generate alerts based on metric thresholds
        for alert_type in alert_types:
            metric_name = alert_type['metric']
            threshold = alert_type['threshold']
            
            for ts, value in self.metrics[metric_name]:
                # Skip if this data point is not in the time range
                if not (start_time <= ts <= end_time):
                    continue
                
                # Check if this should trigger an alert
                if value > threshold and random.random() < alert_type['probability']:
                    # Create an alert
                    alert = Alert(
                        id=f'alert-{alert_id}',
                        name=alert_type['name'],
                        description=f'{metric_name} exceeded threshold of {threshold}',
                        status='firing',
                        severity=alert_type['severity'],
                        timestamp=ts,
                        source=MonitoringSystemType.DEMO,
                        metadata={
                            'labels': {
                                'metric': metric_name,
                                'value': value,
                                'threshold': threshold
                            },
                            'annotations': {
                                'summary': f'{alert_type["name"]} - {value:.2f} > {threshold}'
                            }
                        }
                    )
                    alerts.append(alert)
                    alert_id += 1
        
        # Sort alerts by timestamp
        alerts.sort(key=lambda x: x.timestamp)
        return alerts
    
    async def demo_trend_detection(self):
        """Demonstrate trend detection."""
        print_section("1. Trend Detection")
        
        # Analyze trends for each metric
        for metric_name in self.metrics.keys():
            print(f"\n{Colors.BOLD}Analyzing trends for {metric_name}:{Colors.ENDC}")
            
            # Detect trends
            trend = self.historical_analyzer.detect_trends(metric_name)
            
            if trend:
                direction_emoji = {
                    TrendDirection.INCREASING: '📈',
                    TrendDirection.DECREASING: '📉',
                    TrendDirection.STABLE: '➡️',
                    TrendDirection.UNKNOWN: '❓'
                }.get(trend.direction, '❓')
                
                print(f"  {direction_emoji} {trend.direction.value.upper()} trend detected")
                print(f"  • Strength: {trend.strength:.2f} (confidence: {trend.confidence:.2f})")
                print(f"  • Slope: {trend.slope:.6f} units/second")
                print(f"  • Value change: {trend.start_value:.2f} → {trend.end_value:.2f}")
                print(f"  • Time range: {trend.start_time} to {trend.end_time}")
                
                # Provide interpretation
                if trend.direction == TrendDirection.INCREASING and trend.confidence > 0.8:
                    if 'cpu' in metric_name or 'memory' in metric_name:
                        print_warning("  Warning: Increasing resource usage may indicate a potential issue")
                    elif 'error' in metric_name:
                        print_error("  Critical: Increasing error rate detected")
            else:
                print("  No significant trend detected")
    
    async def demo_anomaly_detection(self):
        """Demonstrate anomaly detection."""
        print_section("2. Anomaly Detection")
        
        # Analyze anomalies for each metric
        for metric_name in self.metrics.keys():
            print(f"\n{Colors.BOLD}Detecting anomalies in {metric_name}:{Colors.ENDC}")
            
            # Detect anomalies using Z-score method
            anomalies = self.historical_analyzer.detect_anomalies(
                metric_name,
                method='zscore',
                threshold=3.0
            )
            
            if anomalies:
                print(f"  Found {len(anomalies)} anomalies:")
                
                # Group anomalies by type
                anomalies_by_type = {}
                for anomaly in anomalies:
                    if anomaly.anomaly_type not in anomalies_by_type:
                        anomalies_by_type[anomaly.anomaly_type] = 0
                    anomalies_by_type[anomaly.anomaly_type] += 1
                
                # Print summary by type
                for anomaly_type, count in anomalies_by_type.items():
                    type_emoji = '🔺' if anomaly_type == AnomalyType.SPIKE else '🔻'
                    print(f"  • {type_emoji} {count} {anomaly_type.value} anomalies")
                
                # Print details of the most severe anomaly
                most_severe = max(anomalies, key=lambda x: abs(x.deviation))
                print(f"\n  Most severe anomaly:")
                print(f"  • Time: {most_severe.timestamp}")
                print(f"  • Value: {most_severe.value:.2f} (expected ~{most_severe.expected_value:.2f})")
                print(f"  • Type: {most_severe.anomaly_type.value}")
                print(f"  • Deviation: {most_severe.deviation:.2f}σ")
                print(f"  • Confidence: {most_severe.confidence:.2f}")
                
                # Provide interpretation
                if most_severe.anomaly_type == AnomalyType.SPIKE and 'cpu' in metric_name:
                    print_warning("  Warning: CPU spike detected, may indicate performance issues")
                elif most_severe.anomaly_type == AnomalyType.DIP and 'throughput' in metric_name:
                    print_warning("  Warning: Network throughput drop detected, may indicate connectivity issues")
            else:
                print("  No anomalies detected")
    
    async def demo_seasonality_analysis(self):
        """Demonstrate seasonality analysis."""
        print_section("3. Seasonality Analysis")
        
        # Analyze seasonality for each metric
        for metric_name in self.metrics.keys():
            print(f"\n{Colors.BOLD}Analyzing seasonality in {metric_name}:{Colors.ENDC}")
            
            # Detect seasonality
            seasonality = self.historical_analyzer.analyze_seasonality(metric_name)
            
            if seasonality.get('has_seasonality', False):
                print("  🕒 Significant seasonality detected!")
                print(f"  • Period: {seasonality['period']} {seasonality['period_units']}")
                print(f"  • Strength: {seasonality['strength']:.2f} (confidence: {seasonality['confidence']:.2f})")
                print(f"  • Is stationary: {'Yes' if seasonality['is_stationary'] else 'No'}")
                
                # Provide interpretation
                if 'cpu' in metric_name and seasonality['period'] == 24:
                    print("  📊 This daily pattern in CPU usage is normal for systems with regular daily traffic")
                elif 'network' in metric_name and seasonality['period'] == 24:
                    print("  🌐 Network traffic often shows daily patterns based on user activity")
                
                # Check if the pattern is expected
                if not seasonality['is_stationary'] and 'cpu' in metric_name:
                    print_warning("  Warning: Non-stationary CPU pattern may indicate changing usage patterns")
            else:
                print("  No significant seasonality detected")
                if 'reason' in seasonality:
                    print(f"  ({seasonality['reason']})")
    
    async def demo_alert_pattern_detection(self):
        """Demonstrate alert pattern detection."""
        print_section("4. Alert Pattern Detection")
        
        # Detect alert patterns
        patterns = self.historical_analyzer.detect_alert_patterns()
        
        if patterns:
            print(f"\n{Colors.BOLD}Detected {len(patterns)} alert patterns:{Colors.ENDC}")
            
            for i, pattern in enumerate(patterns[:3], 1):  # Show top 3 patterns
                print(f"\n{i}. {pattern['alert_name']}:")
                print(f"   • Occurrences: {pattern['occurrences']}")
                print(f"   • First occurrence: {pattern['first_occurrence']}")
                print(f"   • Last occurrence: {pattern['last_occurrence']}")
                print(f"   • Average interval: {pattern['avg_interval_seconds']/3600:.1f} hours")
                print(f"   • Regularity: {pattern['regularity']:.2f} (1.0 is perfectly regular)")
                print(f"   • Confidence: {pattern['confidence']:.2f}")
                
                # Provide interpretation
                if pattern['regularity'] > 0.7 and 'CPU' in pattern['alert_name']:
                    print_warning("   ⚠️  This regular pattern of CPU alerts may indicate a recurring issue")
                
                # Suggest actions
                if 'suggested_actions' in pattern:
                    print(f"\n   {Colors.OKBLUE}Suggested actions:{Colors.ENDC}")
                    for action in pattern['suggested_actions']:
                        print(f"   • {action}")
        else:
            print("No significant alert patterns detected")
    
    async def demo_integrated_analysis(self):
        """Demonstrate integrated analysis using the MCP server."""
        print_section("5. Integrated Analysis with MCP Server")
        
        # Process a sample alert with historical context
        if not self.alerts:
            print("No alerts available for integrated analysis")
            return
        
        # Select a recent alert
        alert = self.alerts[-1]  # Get the most recent alert
        
        print(f"\n{Colors.BOLD}Processing alert: {alert.name}{Colors.ENDC}")
        print(f"• Timestamp: {alert.timestamp}")
        print(f"• Severity: {alert.severity}")
        
        # Process the alert with historical context
        result = await self.historical_analyzer.process_alert(alert)
        
        # Display the analysis results
        print(f"\n{Colors.BOLD}Analysis Results:{Colors.ENDC}")
        
        # Show trends if available
        if 'trends' in result['analysis'] and result['analysis']['trends']:
            print("\n📈 Related Trends:")
            for metric, trend in result['analysis']['trends'].items():
                direction_emoji = '📈' if trend['direction'] == 'increasing' else '📉' if trend['direction'] == 'decreasing' else '➡️'
                print(f"  • {direction_emoji} {metric}: {trend['direction']} (strength: {trend['strength']:.2f}, confidence: {trend['confidence']:.2f})")
        
        # Show anomalies if available
        if 'anomalies' in result['analysis'] and result['analysis']['anomalies']:
            print("\n⚠️  Related Anomalies:")
            for metric, anomalies in result['analysis']['anomalies'].items():
                print(f"  • {metric}:")
                for anomaly in anomalies[:2]:  # Show top 2 anomalies per metric
                    type_emoji = '🔺' if anomaly['type'] == 'spike' else '🔻'
                    print(f"    {type_emoji} {anomaly['timestamp']}: {anomaly['type']} ({anomaly['deviation']:.2f}σ, confidence: {anomaly['confidence']:.2f})")
        
        # Show LLM analysis if available
        if 'llm' in result['analysis']:
            print(f"\n{Colors.BOLD}AI-Powered Analysis:{Colors.ENDC}")
            print(result['analysis']['llm'])
        
        print("\n✅ Alert processing complete")

async def main():
    """Run the demo."""
    demo = HistoricalAnalysisDemo()
    await demo.run_demo()

if __name__ == "__main__":
    asyncio.run(main())
