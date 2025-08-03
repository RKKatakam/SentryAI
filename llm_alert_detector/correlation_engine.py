"""
Advanced Alert Correlation Engine

This module provides sophisticated alert correlation capabilities to group related
alerts into meaningful incidents.
"""
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum, auto
import logging
import re
from collections import defaultdict

from .config import MonitoringSystemType
from .models import Alert

logger = logging.getLogger(__name__)

class CorrelationStrategy(Enum):
    """Different strategies for correlating alerts"""
    TIME_BASED = auto()
    HOST_BASED = auto()
    SERVICE_BASED = auto()
    METRIC_BASED = auto()
    SEMANTIC = auto()

@dataclass
class CorrelationRule:
    """Defines a rule for correlating alerts"""
    name: str
    strategy: CorrelationStrategy
    time_window: timedelta = timedelta(minutes=30)
    metadata_fields: List[str] = field(default_factory=lambda: ['host', 'service', 'namespace'])
    similarity_threshold: float = 0.7
    enabled: bool = True

class CorrelationEngine:
    """Advanced alert correlation engine with multiple correlation strategies"""
    
    def __init__(self, rules: Optional[List[CorrelationRule]] = None):
        """Initialize the correlation engine with optional custom rules"""
        self.rules = rules or self._get_default_rules()
    
    def _get_default_rules(self) -> List[CorrelationRule]:
        """Get the default set of correlation rules"""
        return [
            CorrelationRule(
                name="same_host_short_window",
                strategy=CorrelationStrategy.HOST_BASED,
                time_window=timedelta(minutes=5),
                metadata_fields=['host']
            ),
            CorrelationRule(
                name="same_service_medium_window",
                strategy=CorrelationStrategy.SERVICE_BASED,
                time_window=timedelta(minutes=15),
                metadata_fields=['service', 'namespace']
            ),
            CorrelationRule(
                name="similar_metrics",
                strategy=CorrelationStrategy.METRIC_BASED,
                time_window=timedelta(minutes=30),
                similarity_threshold=0.8
            )
        ]
    
    def correlate_alerts(self, alerts: List[Alert]) -> List[List[Alert]]:
        """
        Correlate alerts into groups based on configured rules.
        
        Args:
            alerts: List of alerts to correlate
            
        Returns:
            List of alert groups where each group contains related alerts
        """
        if not alerts:
            return []
            
        # Sort alerts by timestamp
        sorted_alerts = sorted(alerts, key=lambda x: x.timestamp)
        
        # Apply each correlation rule in sequence
        alert_groups = []
        processed_alert_ids = set()
        
        for rule in [r for r in self.rules if r.enabled]:
            # Skip if all alerts are already processed
            if len(processed_alert_ids) >= len(alerts):
                break
                
            # Get unprocessed alerts for this rule
            unprocessed_alerts = [a for a in sorted_alerts if a.id not in processed_alert_ids]
            
            # Apply correlation rule
            if rule.strategy == CorrelationStrategy.TIME_BASED:
                groups = self._correlate_by_time(unprocessed_alerts, rule.time_window)
            elif rule.strategy == CorrelationStrategy.HOST_BASED:
                groups = self._correlate_by_metadata(unprocessed_alerts, rule.metadata_fields, rule.time_window)
            elif rule.strategy == CorrelationStrategy.SERVICE_BASED:
                groups = self._correlate_by_metadata(unprocessed_alerts, rule.metadata_fields, rule.time_window)
            elif rule.strategy == CorrelationStrategy.METRIC_BASED:
                groups = self._correlate_by_metrics(unprocessed_alerts, rule.similarity_threshold, rule.time_window)
            elif rule.strategy == CorrelationStrategy.SEMANTIC:
                groups = self._correlate_semantically(unprocessed_alerts, rule.similarity_threshold, rule.time_window)
            else:
                logger.warning(f"Unknown correlation strategy: {rule.strategy}")
                continue
                
            # Add new groups and mark alerts as processed
            for group in groups:
                alert_groups.append(group)
                processed_alert_ids.update(a.id for a in group)
        
        # Create groups for any remaining unprocessed alerts
        remaining_alerts = [a for a in sorted_alerts if a.id not in processed_alert_ids]
        if remaining_alerts:
            for alert in remaining_alerts:
                alert_groups.append([alert])
        
        return alert_groups
    
    def _correlate_by_time(self, alerts: List[Alert], time_window: timedelta) -> List[List[Alert]]:
        """Correlate alerts based on time proximity"""
        if not alerts:
            return []
            
        alerts = sorted(alerts, key=lambda x: x.timestamp)
        groups = []
        current_group = [alerts[0]]
        
        for alert in alerts[1:]:
            time_diff = alert.timestamp - current_group[-1].timestamp
            if time_diff <= time_window:
                current_group.append(alert)
            else:
                if len(current_group) > 1:  # Only include groups with multiple alerts
                    groups.append(current_group)
                current_group = [alert]
        
        if len(current_group) > 1:
            groups.append(current_group)
            
        return groups
    
    def _correlate_by_metadata(
        self, 
        alerts: List[Alert], 
        metadata_fields: List[str],
        time_window: timedelta
    ) -> List[List[Alert]]:
        """Correlate alerts based on matching metadata fields"""
        if not alerts or not metadata_fields:
            return []
            
        # Group alerts by matching metadata values
        metadata_groups = defaultdict(list)
        
        for alert in alerts:
            key_parts = []
            for field in metadata_fields:
                value = alert.metadata.get(field)
                if value is not None:
                    key_parts.append(f"{field}:{value}")
            
            if key_parts:
                key = "|".join(sorted(key_parts))
                metadata_groups[key].append(alert)
        
        # Further split groups by time window
        final_groups = []
        
        for group in metadata_groups.values():
            if len(group) > 1:
                # Sort by timestamp and split by time window
                sorted_group = sorted(group, key=lambda x: x.timestamp)
                time_groups = []
                current_time_group = [sorted_group[0]]
                
                for alert in sorted_group[1:]:
                    time_diff = alert.timestamp - current_time_group[-1].timestamp
                    if time_diff <= time_window:
                        current_time_group.append(alert)
                    else:
                        if len(current_time_group) > 1:
                            time_groups.append(current_time_group)
                        current_time_group = [alert]
                
                if len(current_time_group) > 1:
                    time_groups.append(current_time_group)
                
                final_groups.extend(time_groups)
        
        return final_groups
    
    def _correlate_by_metrics(
        self, 
        alerts: List[Alert], 
        similarity_threshold: float,
        time_window: timedelta
    ) -> List[List[Alert]]:
        """
        Correlate alerts based on metric similarity.
        This is a simplified version - in a real implementation, you'd use more sophisticated
        time series similarity measures.
        """
        if not alerts:
            return []
            
        # Group alerts by time window first
        time_groups = self._correlate_by_time(alerts, time_window)
        
        # For each time group, check if alerts have similar metrics
        similar_groups = []
        
        for group in time_groups:
            if len(group) < 2:
                continue
                
            # Get all unique metric names from alerts
            all_metrics = set()
            for alert in group:
                if hasattr(alert, 'metrics') and alert.metrics:
                    all_metrics.update(alert.metrics.keys())
            
            # For each metric, check if it appears in multiple alerts
            metric_to_alerts = defaultdict(list)
            for alert in group:
                if hasattr(alert, 'metrics') and alert.metrics:
                    for metric_name in alert.metrics.keys():
                        metric_to_alerts[metric_name].append(alert)
            
            # Find metrics that appear in multiple alerts
            shared_metrics = {m: alrts for m, alrts in metric_to_alerts.items() 
                            if len(alrts) > 1}
            
            if shared_metrics:
                # Group alerts that share metrics
                alert_groups = []
                processed = set()
                
                for alert in group:
                    if alert.id in processed:
                        continue
                        
                    # Find all alerts that share metrics with this one
                    related_alerts = {alert}
                    queue = [alert]
                    
                    while queue:
                        current = queue.pop()
                        for metric_name, metric_alerts in shared_metrics.items():
                            if current in metric_alerts:
                                for related in metric_alerts:
                                    if related.id not in {a.id for a in related_alerts}:
                                        related_alerts.add(related)
                                        queue.append(related)
                    
                    if len(related_alerts) > 1:
                        alert_groups.append(list(related_alerts))
                        processed.update(a.id for a in related_alerts)
                
                similar_groups.extend(alert_groups)
        
        return similar_groups
    
    def _correlate_semantically(
        self, 
        alerts: List[Alert], 
        similarity_threshold: float,
        time_window: timedelta
    ) -> List[List[Alert]]:
        """
        Correlate alerts based on semantic similarity of their descriptions.
        This is a placeholder - in a real implementation, you'd use NLP techniques
        to compute semantic similarity between alert descriptions.
        """
        # This is a simplified version - in practice, you'd use something like:
        # - Sentence embeddings (e.g., from spaCy, Sentence-BERT, etc.)
        # - Pre-trained language models
        # - Custom similarity metrics
        
        # For now, we'll just group alerts with similar descriptions
        # based on simple word overlap
        if not alerts:
            return []
            
        # First group by time window
        time_groups = self._correlate_by_time(alerts, time_window)
        
        similar_groups = []
        
        for group in time_groups:
            if len(group) < 2:
                continue
                
            # Simple word-based similarity
            alert_texts = [
                f"{a.name} {a.description}".lower().split()
                for a in group
            ]
            
            # Create a similarity matrix
            n = len(group)
            similarity = [[0] * n for _ in range(n)]
            
            for i in range(n):
                for j in range(i+1, n):
                    set_i = set(alert_texts[i])
                    set_j = set(alert_texts[j])
                    common = len(set_i & set_j)
                    union = len(set_i | set_j)
                    if union > 0:
                        similarity[i][j] = similarity[j][i] = common / union
            
            # Group alerts with similarity above threshold
            processed = set()
            
            for i in range(n):
                if i in processed:
                    continue
                    
                similar = {i}
                queue = [i]
                
                while queue:
                    current = queue.pop()
                    for j in range(n):
                        if (j not in similar and 
                            j != current and 
                            similarity[current][j] >= similarity_threshold):
                            similar.add(j)
                            queue.append(j)
                
                if len(similar) > 1:
                    similar_group = [group[idx] for idx in similar]
                    similar_groups.append(similar_group)
                    processed.update(similar)
        
        return similar_groups
