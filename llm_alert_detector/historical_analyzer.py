"""
Historical Analyzer Module

This module provides functionality for analyzing historical metrics and alert data
to detect trends, anomalies, and patterns in system behavior.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Dict, List, Optional, Any, Tuple, Union
import math
import statistics
import numpy as np
from scipy import stats
from statsmodels.tsa.stattools import adfuller
from statsmodels.tsa.seasonal import seasonal_decompose
import pandas as pd
from dataclasses import dataclass
from typing import List, Dict, Optional, Any, Tuple
from datetime import datetime
import logging

# Configure logging
logger = logging.getLogger(__name__)

class TrendDirection(Enum):
    """Direction of a detected trend."""
    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    UNKNOWN = "unknown"


class AnomalyType(Enum):
    """Type of detected anomaly."""
    SPIKE = "spike"
    DIP = "dip"
    STEP_CHANGE = "step_change"
    SEASONAL = "seasonal"
    UNUSUAL_PATTERN = "unusual_pattern"


@dataclass
class TrendAnalysisResult:
    """Result of trend analysis for a metric."""
    direction: TrendDirection
    strength: float  # 0-1, where 1 is a perfect trend
    confidence: float  # 0-1, statistical confidence in the trend
    slope: float  # Slope of the trend line (units/second)
    start_value: float
    end_value: float
    start_time: datetime
    end_time: datetime


@dataclass
class Anomaly:
    """Represents a detected anomaly in metric data."""
    timestamp: datetime
    value: float
    expected_value: float
    deviation: float  # In standard deviations from expected
    anomaly_type: AnomalyType
    confidence: float  # 0-1 confidence score
    metadata: Dict[str, Any] = field(default_factory=dict)


class HistoricalAnalyzer:
    """
    Analyzes historical metrics and alerts to detect trends, anomalies, and patterns.
    
    This class provides methods to analyze time series data for various patterns,
    including trends, seasonality, and anomalies. It also maintains a history
    of alerts for pattern detection.
    """
    
    def __init__(
        self,
        history_window: timedelta = timedelta(days=30),
        min_data_points: int = 10,
        anomaly_threshold: float = 3.0,  # Standard deviations
        trend_confidence: float = 0.9,  # 90% confidence
        seasonality_analysis_window: timedelta = timedelta(weeks=4)
    ):
        """
        Initialize the HistoricalAnalyzer.
        
        Args:
            history_window: How far back to keep historical data
            min_data_points: Minimum number of data points required for analysis
            anomaly_threshold: Number of standard deviations to consider a point anomalous
            trend_confidence: Minimum confidence level to consider a trend significant
            seasonality_analysis_window: Time window to use for seasonality analysis
        """
        self.history_window = history_window
        self.min_data_points = min_data_points
        self.anomaly_threshold = anomaly_threshold
        self.trend_confidence = trend_confidence
        self.seasonality_analysis_window = seasonality_analysis_window
        
        # In-memory storage for metrics and alerts
        self.metrics: Dict[str, List[Tuple[datetime, float]]] = {}
        self.alert_history: List[Dict] = []
        
        # Caches for analysis results
        self._trend_cache: Dict[str, Tuple[datetime, TrendAnalysisResult]] = {}
        self._anomaly_cache: Dict[str, Tuple[datetime, List[Anomaly]]] = {}
        self._seasonality_cache: Dict[str, Tuple[datetime, Dict]] = {}
        self._alert_patterns_cache: Optional[Tuple[datetime, List[Dict]]] = None
        
        # Cache TTLs
        self.cache_ttl = {
            'trend': timedelta(minutes=15),
            'anomaly': timedelta(minutes=30),
            'seasonality': timedelta(hours=1),
            'alert_patterns': timedelta(hours=6)
        }
    
    def add_metric_data(self, metric_name: str, timestamp: datetime, value: float) -> None:
        """
        Add a new metric data point to the historical record.
        
        Args:
            metric_name: Name of the metric
            timestamp: When the metric was recorded
            value: The metric value
        """
        if metric_name not in self.metrics:
            self.metrics[metric_name] = []
        
        # Add the new data point
        self.metrics[metric_name].append((timestamp, value))
        
        # Keep data sorted by timestamp
        self.metrics[metric_name].sort(key=lambda x: x[0])
        
        # Clean up old data
        self._cleanup_old_data()
        
        # Invalidate relevant caches
        self._invalidate_cache(metric_name)
    
    def add_alert(self, alert: Dict) -> None:
        """
        Add an alert to the historical record.
        
        Args:
            alert: Alert dictionary with at least 'id', 'timestamp', and 'name' fields
        """
        self.alert_history.append(alert)
        self._alert_patterns_cache = None  # Invalidate alert patterns cache
    
    def get_metric_history(
        self,
        metric_name: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> List[Tuple[datetime, float]]:
        """
        Get historical metric data within a time range.
        
        Args:
            metric_name: Name of the metric to retrieve
            start_time: Optional start time filter
            end_time: Optional end time filter
            
        Returns:
            List of (timestamp, value) tuples, sorted by timestamp
        """
        if metric_name not in self.metrics:
            return []
        
        data = self.metrics[metric_name]
        
        if start_time or end_time:
            return [
                (ts, val) for ts, val in data
                if (start_time is None or ts >= start_time) and 
                   (end_time is None or ts <= end_time)
            ]
        
        return data
    
    def detect_trends(
        self,
        metric_name: str,
        time_window: Optional[timedelta] = None,
        min_confidence: Optional[float] = None
    ) -> Optional[TrendAnalysisResult]:
        """
        Detect trends in a metric over time.
        
        Args:
            metric_name: Name of the metric to analyze
            time_window: Time window to analyze (defaults to history window)
            min_confidence: Minimum confidence threshold (overrides instance default)
            
        Returns:
            TrendAnalysisResult if a trend is detected, None otherwise
        """
        if min_confidence is None:
            min_confidence = self.trend_confidence
        
        # Check cache first
        cache_key = f"{metric_name}:{time_window}"
        if cache_key in self._trend_cache:
            last_updated, cached_result = self._trend_cache[cache_key]
            if datetime.utcnow() - last_updated < self.cache_ttl['trend']:
                return cached_result
        
        # Get the data
        end_time = datetime.utcnow()
        start_time = end_time - (time_window or self.history_window)
        data = self.get_metric_history(metric_name, start_time, end_time)
        
        if len(data) < self.min_data_points:
            return None
        
        # Extract timestamps and values
        timestamps, values = zip(*data)
        
        # Convert timestamps to numerical values (seconds since start)
        time_numeric = np.array([(ts - start_time).total_seconds() for ts in timestamps])
        values_np = np.array(values)
        
        # Calculate linear regression
        slope, intercept, r_value, p_value, std_err = stats.linregress(time_numeric, values_np)
        
        # Calculate Mann-Kendall trend test
        mk_test = stats.kendalltau(time_numeric, values_np)
        
        # Determine trend direction
        if abs(slope) < 1e-10:  # Effectively zero slope
            direction = TrendDirection.STABLE
        elif slope > 0:
            direction = TrendDirection.INCREASING
        else:
            direction = TrendDirection.DECREASING
        
        # Calculate trend strength (absolute correlation coefficient)
        strength = abs(r_value)
        
        # Calculate confidence (1 - p-value from Mann-Kendall test)
        confidence = 1.0 - (mk_test.pvalue if not np.isnan(mk_test.pvalue) else 1.0)
        
        # Only return a result if it meets the confidence threshold
        if confidence < min_confidence:
            return None
        
        # Create result object
        result = TrendAnalysisResult(
            direction=direction,
            strength=strength,
            confidence=confidence,
            slope=slope,
            start_value=values[0],
            end_value=values[-1],
            start_time=timestamps[0],
            end_time=timestamps[-1]
        )
        
        # Update cache
        self._trend_cache[cache_key] = (datetime.utcnow(), result)
        
        return result
    
    def detect_anomalies(
        self,
        metric_name: str,
        time_window: Optional[timedelta] = None,
        threshold: Optional[float] = None,
        method: str = 'zscore'
    ) -> List[Anomaly]:
        """
        Detect anomalies in a metric's historical data.
        
        Args:
            metric_name: Name of the metric to analyze
            time_window: Time window to analyze (defaults to history window)
            threshold: Number of standard deviations to consider anomalous
            method: Detection method ('zscore' or 'iqr')
            
        Returns:
            List of detected anomalies
        """
        if threshold is None:
            threshold = self.anomaly_threshold
        
        # Check cache first
        cache_key = f"{metric_name}:{time_window}:{threshold}:{method}"
        if cache_key in self._anomaly_cache:
            last_updated, cached_result = self._anomaly_cache[cache_key]
            if datetime.utcnow() - last_updated < self.cache_ttl['anomaly']:
                return cached_result
        
        # Get the data
        end_time = datetime.utcnow()
        start_time = end_time - (time_window or self.history_window)
        data = self.get_metric_history(metric_name, start_time, end_time)
        
        if len(data) < self.min_data_points:
            return []
        
        # Extract timestamps and values
        timestamps, values = zip(*data)
        values_np = np.array(values)
        
        anomalies = []
        
        if method == 'zscore':
            # Z-score based anomaly detection
            mean = np.mean(values_np)
            std = np.std(values_np)
            
            if std == 0:  # No variation in data
                return []
                
            z_scores = np.abs((values_np - mean) / std)
            
            for i, (ts, val, z) in enumerate(zip(timestamps, values, z_scores)):
                if z > threshold:
                    anomaly_type = (
                        AnomalyType.SPIKE if val > mean 
                        else AnomalyType.DIP
                    )
                    
                    anomalies.append(Anomaly(
                        timestamp=ts,
                        value=val,
                        expected_value=mean,
                        deviation=z,
                        anomaly_type=anomaly_type,
                        confidence=min(1.0, z / threshold),  # Cap at 1.0
                        metadata={
                            'method': 'zscore',
                            'z_score': float(z),
                            'mean': float(mean),
                            'std': float(std)
                        }
                    ))
        
        elif method == 'iqr':
            # Interquartile Range (IQR) based anomaly detection
            q1 = np.percentile(values_np, 25)
            q3 = np.percentile(values_np, 75)
            iqr = q3 - q1
            
            if iqr == 0:  # No variation in IQR
                return []
                
            lower_bound = q1 - (threshold * iqr)
            upper_bound = q3 + (threshold * iqr)
            
            for i, (ts, val) in enumerate(zip(timestamps, values)):
                if val < lower_bound or val > upper_bound:
                    anomaly_type = (
                        AnomalyType.SPIKE if val > upper_bound 
                        else AnomalyType.DIP
                    )
                    
                    # Calculate how many IQRs outside the bounds
                    deviation = (
                        (val - upper_bound) / iqr if val > upper_bound
                        else (lower_bound - val) / iqr
                    )
                    
                    anomalies.append(Anomaly(
                        timestamp=ts,
                        value=val,
                        expected_value=q3 if val > upper_bound else q1,
                        deviation=deviation,
                        anomaly_type=anomaly_type,
                        confidence=min(1.0, deviation / threshold),  # Cap at 1.0
                        metadata={
                            'method': 'iqr',
                            'q1': float(q1),
                            'q3': float(q3),
                            'iqr': float(iqr)
                        }
                    ))
        
        # Sort anomalies by timestamp (newest first)
        anomalies.sort(key=lambda x: x.timestamp, reverse=True)
        
        # Update cache
        self._anomaly_cache[cache_key] = (datetime.utcnow(), anomalies)
        
        return anomalies
    
    def analyze_seasonality(
        self,
        metric_name: str,
        time_window: Optional[timedelta] = None,
        min_seasonal_periods: int = 2
    ) -> Dict[str, Any]:
        """
        Analyze seasonality in a metric's historical data.
        
        Args:
            metric_name: Name of the metric to analyze
            time_window: Time window to analyze (defaults to seasonality window)
            min_seasonal_periods: Minimum number of seasonal periods required
            
        Returns:
            Dictionary with seasonality analysis results
        """
        # Check cache first
        cache_key = f"{metric_name}:{time_window}"
        if cache_key in self._seasonality_cache:
            last_updated, cached_result = self._seasonality_cache[cache_key]
            if datetime.utcnow() - last_updated < self.cache_ttl['seasonality']:
                return cached_result
        
        # Get the data
        end_time = datetime.utcnow()
        start_time = end_time - (time_window or self.seasonality_analysis_window)
        data = self.get_metric_history(metric_name, start_time, end_time)
        
        if len(data) < 24:  # Need at least 24 data points for meaningful analysis
            return {
                'has_seasonality': False,
                'reason': 'Insufficient data points for analysis',
                'required_points': 24,
                'available_points': len(data)
            }
        
        # Convert to pandas Series for easier manipulation
        timestamps, values = zip(*data)
        series = pd.Series(
            values,
            index=pd.DatetimeIndex(timestamps)
        )
        
        # Resample to handle irregular time intervals
        # Use mean to aggregate values in the same time period
        resampled = series.resample('1h').mean().ffill()
        
        # Check if we have enough data after resampling
        if len(resampled) < 24:  # Need at least 24 hours of data
            return {
                'has_seasonality': False,
                'reason': 'Insufficient data points after resampling',
                'required_points': 24,
                'available_points': len(resampled)
            }
        
        # Perform seasonal decomposition
        try:
            # Try daily seasonality first (24 hours)
            period = 24
            result = seasonal_decompose(
                resampled, 
                period=period,
                extrapolate_trend='freq'
            )
            
            # Calculate seasonality strength (1 - residual/variance)
            variance = np.var(resampled)
            if variance == 0:
                seasonal_strength = 0.0
            else:
                seasonal_strength = 1.0 - (np.var(result.resid) / variance)
            
            # Check if seasonality is significant
            has_seasonality = (
                seasonal_strength > 0.3 and  # At least 30% of variance explained by seasonality
                len(resampled) >= period * min_seasonal_periods  # Enough periods to detect seasonality
            )
            
            # Check if the series is stationary (ADF test)
            adf_result = self._check_stationarity(resampled)
            
            # Prepare result
            result_dict = {
                'has_seasonality': has_seasonality,
                'strength': float(seasonal_strength),
                'confidence': min(1.0, seasonal_strength * 1.5),  # Cap at 1.0
                'period': period,
                'period_units': 'hours',
                'is_stationary': adf_result['is_stationary'],
                'adf_p_value': adf_result['p_value'],
                'adf_critical_values': adf_result['critical_values'],
                'data_points': len(resampled)
            }
            
            # Update cache
            self._seasonality_cache[cache_key] = (datetime.utcnow(), result_dict)
            
            return result_dict
            
        except Exception as e:
            logger.warning(f"Error in seasonality analysis: {str(e)}")
            return {
                'has_seasonality': False,
                'error': str(e),
                'data_points': len(resampled) if 'resampled' in locals() else 0
            }
    
    def detect_alert_patterns(
        self,
        time_window: Optional[timedelta] = None,
        min_occurrences: int = 3,
        min_confidence: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Detect patterns in alert occurrences.
        
        Args:
            time_window: Time window to analyze (defaults to history window)
            min_occurrences: Minimum number of occurrences to consider a pattern
            min_confidence: Minimum confidence score (0-1) to consider a pattern valid
            
        Returns:
            List of detected alert patterns with metadata
        """
        # Check cache first
        if self._alert_patterns_cache:
            last_updated, cached_result = self._alert_patterns_cache
            if datetime.utcnow() - last_updated < self.cache_ttl['alert_patterns']:
                return cached_result
        
        end_time = datetime.utcnow()
        start_time = end_time - (time_window or self.history_window)
        
        # Filter alerts within the time window
        recent_alerts = [
            alert for alert in self.alert_history
            if hasattr(alert, 'timestamp') and 
               isinstance(alert.timestamp, datetime) and
               start_time <= alert.timestamp <= end_time
        ]
        
        if not recent_alerts:
            return []
        
        # Group alerts by name
        alerts_by_name = {}
        for alert in recent_alerts:
            alert_name = getattr(alert, 'name', 'unknown')
            if alert_name not in alerts_by_name:
                alerts_by_name[alert_name] = []
            alerts_by_name[alert_name].append(alert)
        
        patterns = []
        
        # Analyze each alert type for patterns
        for alert_name, alerts in alerts_by_name.items():
            if len(alerts) < min_occurrences:
                continue
            
            # Sort alerts by timestamp
            alerts_sorted = sorted(alerts, key=lambda x: x.timestamp)
            
            # Calculate time intervals between consecutive alerts
            intervals = []
            for i in range(1, len(alerts_sorted)):
                time_diff = (alerts_sorted[i].timestamp - alerts_sorted[i-1].timestamp).total_seconds()
                intervals.append(time_diff)
            
            if not intervals:
                continue
            
            # Calculate average interval and standard deviation
            avg_interval = statistics.mean(intervals)
            if len(intervals) > 1:
                std_interval = statistics.stdev(intervals)
                # Coefficient of variation (std/mean) - lower is more regular
                cv = std_interval / avg_interval if avg_interval > 0 else float('inf')
                # Convert to a regularity score (0-1, higher is more regular)
                regularity = 1.0 / (1.0 + cv)
            else:
                regularity = 0.0
            
            # Calculate confidence based on number of occurrences and regularity
            confidence = min(1.0, 0.3 + (0.7 * regularity * (len(alerts) / (min_occurrences + 2))))
            
            if confidence >= min_confidence:
                patterns.append({
                    'alert_name': alert_name,
                    'occurrences': len(alerts),
                    'first_occurrence': min(a.timestamp for a in alerts_sorted).isoformat(),
                    'last_occurrence': max(a.timestamp for a in alerts_sorted).isoformat(),
                    'avg_interval_seconds': avg_interval,
                    'regularity': regularity,
                    'confidence': confidence,
                    'suggested_actions': [
                        f"Monitor for reoccurrence in ~{int(avg_interval/3600)} hours"
                    ]
                })
        
        # Sort patterns by confidence (highest first)
        patterns.sort(key=lambda x: x['confidence'], reverse=True)
        
        # Update cache
        self._alert_patterns_cache = (datetime.utcnow(), patterns)
        
        return patterns
    
    async def process_alert(self, alert: 'Alert') -> Dict[str, Any]:
        """
        Process a new alert with historical context analysis.
        
        Args:
            alert: The alert to process
            
        Returns:
            Dictionary with analysis results including trends, anomalies, and patterns
        """
        result = {
            'alert_id': getattr(alert, 'id', 'unknown'),
            'alert_name': getattr(alert, 'name', 'unknown'),
            'timestamp': datetime.utcnow().isoformat(),
            'analysis': {}
        }
        
        # Add alert to history
        self.alert_history.append(alert)
        
        # Get recent time window for analysis (last 24 hours by default)
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=24)
        
        try:
            # Detect alert patterns
            patterns = self.detect_alert_patterns(
                time_window=timedelta(hours=24),
                min_occurrences=2,
                min_confidence=0.6
            )
            if patterns:
                result['analysis']['patterns'] = patterns
                
            # If alert has associated metrics, analyze them for trends and anomalies
            if hasattr(alert, 'metadata') and alert.metadata and 'metrics' in alert.metadata:
                for metric_name in alert.metadata['metrics']:
                    # Get metric history
                    metric_data = self.get_metric_history(metric_name, start_time, end_time)
                    if not metric_data or len(metric_data) < self.min_data_points:
                        continue
                        
                    # Detect trends
                    trend = self.detect_trends(metric_name, time_window=timedelta(hours=24))
                    if trend:
                        if 'trends' not in result['analysis']:
                            result['analysis']['trends'] = {}
                        result['analysis']['trends'][metric_name] = {
                            'direction': trend.direction,
                            'strength': trend.strength,
                            'confidence': trend.confidence,
                            'slope': trend.slope
                        }
                    
                    # Detect anomalies
                    anomalies = self.detect_anomalies(metric_name, time_window=timedelta(hours=24))
                    if anomalies:
                        if 'anomalies' not in result['analysis']:
                            result['analysis']['anomalies'] = {}
                        result['analysis']['anomalies'][metric_name] = [
                            {
                                'timestamp': a.timestamp.isoformat(),
                                'value': a.value,
                                'expected_value': a.expected_value,
                                'deviation': a.deviation,
                                'type': a.anomaly_type,
                                'confidence': a.confidence
                            }
                            for a in anomalies
                        ]
                        
        except Exception as e:
            logger.error(f"Error processing alert: {str(e)}", exc_info=True)
            result['error'] = str(e)
            
        return result
        
    def _check_stationarity(self, series: pd.Series, max_lags: int = 24) -> Dict[str, Any]:
        """
        Check if a time series is stationary using the Augmented Dickey-Fuller test.
        
        Args:
            series: Pandas Series with datetime index
            max_lags: Maximum number of lags to consider in the ADF test
            
        Returns:
            Dictionary with test results
        """
        try:
            # Perform ADF test
            adf_result = adfuller(series.dropna(), maxlag=max_lags)
            
            # Extract results
            adf_statistic = adf_result[0]
            p_value = adf_result[1]
            critical_values = adf_result[4]
            
            # Determine if the series is stationary (p-value < 0.05)
            is_stationary = p_value < 0.05
            
            return {
                'is_stationary': is_stationary,
                'adf_statistic': adf_statistic,
                'p_value': p_value,
                'critical_values': critical_values
            }
            
        except Exception as e:
            logger.warning(f"Error in stationarity check: {str(e)}")
            return {
                'is_stationary': False,
                'error': str(e)
            }
    
    def _cleanup_old_data(self) -> None:
        """Remove data points older than the history window."""
        cutoff_time = datetime.utcnow() - self.history_window
        
        for metric_name in list(self.metrics.keys()):
            # Filter out old data points
            self.metrics[metric_name] = [
                (ts, val) for ts, val in self.metrics[metric_name]
                if ts >= cutoff_time
            ]
            
            # Remove empty metric entries
            if not self.metrics[metric_name]:
                del self.metrics[metric_name]
        
        # Clean up old alerts
        self.alert_history = [
            alert for alert in self.alert_history
            if 'timestamp' in alert and alert['timestamp'] >= cutoff_time
        ]
    
    def _invalidate_cache(self, metric_name: str) -> None:
        """Invalidate caches for a specific metric."""
        # Invalidate trend cache for this metric
        self._trend_cache = {
            k: v for k, v in self._trend_cache.items()
            if not k.startswith(f"{metric_name}:")
        }
        
        # Invalidate anomaly cache for this metric
        self._anomaly_cache = {
            k: v for k, v in self._anomaly_cache.items()
            if not k.startswith(f"{metric_name}:")
        }
        
        # Invalidate seasonality cache for this metric
        self._seasonality_cache = {
            k: v for k, v in self._seasonality_cache.items()
            if not k.startswith(f"{metric_name}:")
        }
        
        # Always invalidate alert patterns cache when any alert changes
        self._alert_patterns_cache = None
