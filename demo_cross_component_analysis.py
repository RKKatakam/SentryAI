"""
Cross-Component Analysis Demo

This script demonstrates historical data analysis across multiple components
(Redis, MySQL, BigQuery, and application servers) using mock data.
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any
import matplotlib.pyplot as plt
import numpy as np
from faker import Faker

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MockDataGenerator:
    """Enhanced mock data generator for cross-component analysis."""
    
    def __init__(self, seed: int = 42):
        """Initialize with a fixed seed for reproducibility."""
        self.fake = Faker()
        self.rng = np.random.RandomState(seed)
        self.components = {
            'redis': ['cache_hit_rate', 'memory_used', 'connections', 'commands_processed'],
            'mysql': ['query_latency', 'active_connections', 'queries_per_sec', 'threads_running'],
            'bigquery': ['query_execution_time', 'slots_used', 'queries_completed', 'bytes_processed'],
            'app_servers': ['cpu_usage', 'memory_usage', 'request_latency', 'error_rate']
        }
        self.metrics_history = {}
        
    def generate_correlated_metrics(self, start_time: datetime, end_time: datetime, interval: int = 60) -> Dict[str, List[Dict]]:
        """Generate correlated metrics across all components."""
        delta = end_time - start_time
        num_points = int(delta.total_seconds() / interval) + 1
        timestamps = [start_time + timedelta(seconds=i*interval) for i in range(num_points)]
        
        # Base pattern that will influence all metrics
        base_pattern = self._generate_base_pattern(num_points)
        
        metrics = {}
        
        # Generate metrics for each component
        for component, metric_names in self.components.items():
            metrics[component] = {}
            for metric_name in metric_names:
                # Add component-specific patterns and noise
                metric_data = self._generate_metric_data(
                    base_pattern, 
                    component=component,
                    metric_name=metric_name,
                    num_points=num_points
                )
                
                # Store the metric data with timestamps
                metrics[component][metric_name] = [
                    {"timestamp": ts.isoformat(), "value": val}
                    for ts, val in zip(timestamps, metric_data)
                ]
                
        return metrics
    
    def _generate_base_pattern(self, num_points: int) -> np.ndarray:
        """Generate a base pattern that will influence all metrics."""
        x = np.linspace(0, 10, num_points)
        # Combine multiple periodic patterns to create realistic variations
        pattern = (
            0.5 * np.sin(0.5 * x) +  # Daily pattern
            0.3 * np.sin(0.1 * x) +   # Weekly pattern
            0.2 * np.random.normal(0, 1, num_points)  # Random noise
        )
        return pattern
    
    def _generate_metric_data(self, base_pattern: np.ndarray, component: str, 
                            metric_name: str, num_points: int) -> np.ndarray:
        """Generate data for a specific metric with component-specific patterns."""
        # Scale the base pattern based on component and metric
        if component == 'redis':
            if metric_name == 'cache_hit_rate':
                # Cache hit rate should be high but can dip
                data = 0.7 + 0.2 * base_pattern  # 70-90% range
                # Add some random dips
                dips = self.rng.random(num_points) < 0.01  # 1% chance of dip
                data[dips] *= 0.5
            elif metric_name == 'memory_used':
                # Memory usage with occasional spikes
                data = 0.5 + 0.3 * base_pattern
                spikes = self.rng.random(num_points) < 0.005  # 0.5% chance of spike
                data[spikes] = 0.9 + 0.1 * self.rng.random(np.sum(spikes))
            else:
                data = 0.5 + 0.3 * base_pattern + 0.2 * self.rng.normal(0, 1, num_points)
                
        elif component == 'mysql':
            if metric_name == 'query_latency':
                # Query latency with occasional spikes
                data = 10 + 5 * base_pattern + 2 * self.rng.normal(0, 1, num_points)
                spikes = self.rng.random(num_points) < 0.003  # 0.3% chance of spike
                data[spikes] *= 10
            else:
                data = 0.5 + 0.3 * base_pattern + 0.2 * self.rng.normal(0, 1, num_points)
                
        elif component == 'bigquery':
            if metric_name == 'query_execution_time':
                # Query execution time with some long-running queries
                data = 20 + 10 * base_pattern + 5 * self.rng.normal(0, 1, num_points)
                long_queries = self.rng.random(num_points) < 0.002  # 0.2% chance of long query
                data[long_queries] *= 10
            else:
                data = 0.5 + 0.3 * base_pattern + 0.2 * self.rng.normal(0, 1, num_points)
                
        else:  # app_servers
            if metric_name == 'error_rate':
                # Error rate should be low but can spike
                data = 0.01 + 0.005 * base_pattern
                error_spikes = self.rng.random(num_points) < 0.001  # 0.1% chance of error spike
                data[error_spikes] = 0.1 + 0.1 * self.rng.random(np.sum(error_spikes))
            else:
                data = 0.5 + 0.3 * base_pattern + 0.2 * self.rng.normal(0, 1, num_points)
        
        # Ensure data is within [0, 1] range for normalized metrics
        if 'rate' in metric_name or 'usage' in metric_name:
            data = np.clip(data, 0, 1)
            
        return data

def plot_metrics(metrics: Dict[str, Dict[str, List[Dict]]]):
    """Plot the generated metrics for visualization."""
    import matplotlib.dates as mdates
    
    # Create a figure with subplots for each component
    fig, axes = plt.subplots(len(metrics), 1, figsize=(12, 3*len(metrics)))
    
    for i, (component, component_metrics) in enumerate(metrics.items()):
        ax = axes[i] if len(metrics) > 1 else axes
        ax.set_title(f"{component.upper()} Metrics")
        
        for metric_name, data in component_metrics.items():
            timestamps = [datetime.fromisoformat(d['timestamp']) for d in data]
            values = [d['value'] for d in data]
            
            # Normalize values to [0,1] for consistent scaling
            values = np.array(values)
            if values.max() > 0:
                values = values / values.max()
                
            ax.plot(timestamps, values, label=metric_name)
        
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d %H:%M'))
        ax.legend()
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45)
    
    plt.tight_layout()
    plt.savefig('cross_component_metrics.png')
    logger.info("Saved cross-component metrics visualization to cross_component_metrics.png")

def analyze_correlations(metrics: Dict[str, Dict[str, List[Dict]]]):
    """Analyze correlations between different metrics."""
    from scipy import stats
    import pandas as pd
    
    # Flatten metrics into a DataFrame
    dfs = []
    for component, component_metrics in metrics.items():
        for metric_name, data in component_metrics.items():
            df = pd.DataFrame(data)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp')
            df = df.rename(columns={'value': f"{component}_{metric_name}"})
            dfs.append(df)
    
    # Combine all metrics into a single DataFrame
    combined = pd.concat(dfs, axis=1)
    
    # Calculate correlations
    correlation = combined.corr()
    
    # Find highly correlated metrics (absolute correlation > 0.7)
    high_corr = (correlation.abs() > 0.7) & (correlation.abs() < 1.0)
    high_corr_pairs = []
    
    for i in range(len(high_corr.columns)):
        for j in range(i+1, len(high_corr.columns)):
            if high_corr.iloc[i, j]:
                metric1 = high_corr.columns[i]
                metric2 = high_corr.columns[j]
                corr_value = correlation.iloc[i, j]
                high_corr_pairs.append((metric1, metric2, corr_value))
    
    # Sort by absolute correlation value
    high_corr_pairs.sort(key=lambda x: abs(x[2]), reverse=True)
    
    logger.info("\n=== Highly Correlated Metrics ===")
    for metric1, metric2, corr in high_corr_pairs[:10]:  # Show top 10
        logger.info(f"{metric1} <-> {metric2}: {corr:.3f}")
    
    return high_corr_pairs

async def demo_cross_component_analysis():
    """Demonstrate cross-component analysis with mock data."""
    logger.info("Starting cross-component analysis demo...")
    
    # Generate mock data for the last 7 days
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(days=7)
    
    # Initialize the mock data generator
    generator = MockDataGenerator(seed=42)
    
    # Generate correlated metrics across all components
    logger.info("Generating mock metrics data...")
    metrics = generator.generate_correlated_metrics(
        start_time=start_time,
        end_time=end_time,
        interval=300  # 5-minute intervals
    )
    
    # Plot the metrics
    plot_metrics(metrics)
    
    # Analyze correlations between metrics
    logger.info("Analyzing correlations between components...")
    correlations = analyze_correlations(metrics)
    
    # Print some insights based on the correlations
    if correlations:
        logger.info("\n=== Potential Insights ===")
        for metric1, metric2, corr in correlations[:5]:  # Top 5 correlations
            if abs(corr) > 0.8:  # Only show strong correlations
                logger.info(f"Strong correlation ({corr:.2f}) between {metric1} and {metric2}")
    
    logger.info("\nCross-component analysis demo completed!")

if __name__ == "__main__":
    asyncio.run(demo_cross_component_analysis())
