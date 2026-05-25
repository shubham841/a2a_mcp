"""
Comprehensive Metrics Collection System for A2A MCP

Implements all 7 core metrics as defined in the metrics specification:
1. Agent Discovery Latency
2. MCP Retrieval Time
3. Task Delegation Latency
4. Decision Latency
5. Total System Latency
6. Scalability Trend
7. Reasoning Cost

Plus derived metrics for deeper analysis.
"""

import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from enum import Enum
from datetime import datetime
import json


class MetricSource(Enum):
    """Source of metric data"""
    CACHE = "cache"
    NETWORK = "network"


class MetricType(Enum):
    """Types of metrics"""
    AGENT_DISCOVERY_LATENCY = "agent_discovery_latency"
    AGENT_DISCOVERY_TOTAL_LATENCY = "agent_discovery_total_latency"
    MCP_RETRIEVAL_LATENCY = "mcp_retrieval_latency"
    MCP_RETRIEVAL_FAILURE_LATENCY = "mcp_retrieval_failure_latency"
    AGENT_CARD_FETCH_LATENCY = "agent_card_fetch_latency"
    TASK_DELEGATION_LATENCY = "task_delegation_latency"
    TASK_TOTAL_LATENCY = "task_total_latency"
    AGENT_DECISION_LATENCY = "agent_decision_latency"
    AGENT_TOTAL_LATENCY = "agent_total_latency"
    AGENT_RESPONSE_SIZE = "agent_response_size"
    AGENT_COUNT = "agent_count"


@dataclass
class MetricRecord:
    """Single metric record"""
    metric_type: str
    value: float
    timestamp: str
    tags: Dict[str, str] = field(default_factory=dict)
    trace_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EventRecord:
    """Event record for success/failure tracking"""
    event_type: str  # agent_success, agent_failure
    timestamp: str
    data: Dict[str, Any]
    trace_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MetricsCollector:
    """Collects and aggregates all metrics"""
    
    def __init__(self, trace_id: str):
        self.trace_id = trace_id
        self.metrics: List[MetricRecord] = []
        self.events: List[EventRecord] = []
        self.timers: Dict[str, float] = {}
        self.start_time = time.perf_counter()
    
    def start_timer(self, name: str) -> None:
        """Start a named timer"""
        self.timers[name] = time.perf_counter()
    
    def end_timer(self, name: str) -> float:
        """End a named timer and return elapsed time"""
        if name not in self.timers:
            return 0.0
        elapsed = time.perf_counter() - self.timers[name]
        del self.timers[name]
        return elapsed
    
    def record_metric(
        self,
        metric_type: str,
        value: float,
        tags: Optional[Dict[str, str]] = None
    ) -> None:
        """Record a metric"""
        record = MetricRecord(
            metric_type=metric_type,
            value=value,
            timestamp=datetime.now().isoformat(),
            tags=tags or {},
            trace_id=self.trace_id
        )
        self.metrics.append(record)
    
    def record_event(
        self,
        event_type: str,
        data: Dict[str, Any]
    ) -> None:
        """Record an event"""
        event = EventRecord(
            event_type=event_type,
            timestamp=datetime.now().isoformat(),
            data=data,
            trace_id=self.trace_id
        )
        self.events.append(event)
    
    def get_metrics_dict(self) -> Dict[str, Any]:
        """Get all metrics as dictionary"""
        return {
            "trace_id": self.trace_id,
            "metrics": [m.to_dict() for m in self.metrics],
            "events": [e.to_dict() for e in self.events]
        }


class EmailProcessingMetrics:
    """Metrics for email processing pipeline"""
    
    def __init__(self, email_id: str, trace_id: str):
        self.email_id = email_id
        self.trace_id = trace_id
        self.collector = MetricsCollector(trace_id)
        
        # Phase timings
        self.receiver_start = None
        self.receiver_end = None
        self.categorizer_start = None
        self.categorizer_end = None
        self.agent_start = None
        self.agent_end = None
        self.total_start = time.perf_counter()
        self.total_end = None
        
        # Agent discovery metrics
        self.agent_discovery_latencies: List[float] = []
        self.agent_count = 0
        
        # MCP metrics
        self.mcp_retrieval_latencies: List[float] = []
        self.mcp_failures: List[Dict[str, Any]] = []
        
        # Task delegation metrics
        self.agent_card_fetch_latencies: List[float] = []
        self.task_delegation_latencies: List[float] = []
        
        # Response metrics
        self.response_size = 0
        self.success = False
        self.error = None
    
    def start_receiver_phase(self) -> None:
        """Mark start of email receiver phase"""
        self.receiver_start = time.perf_counter()
        self.collector.start_timer("receiver")
    
    def end_receiver_phase(self) -> float:
        """Mark end of email receiver phase"""
        self.receiver_end = time.perf_counter()
        latency = self.collector.end_timer("receiver")
        self.collector.record_metric(
            "email_receiver_latency",
            latency,
            tags={"email_id": self.email_id, "phase": "receiver"}
        )
        return latency
    
    def start_categorizer_phase(self) -> None:
        """Mark start of email categorizer phase"""
        self.categorizer_start = time.perf_counter()
        self.collector.start_timer("categorizer")
    
    def end_categorizer_phase(self) -> float:
        """Mark end of email categorizer phase"""
        self.categorizer_end = time.perf_counter()
        latency = self.collector.end_timer("categorizer")
        self.collector.record_metric(
            "email_categorizer_latency",
            latency,
            tags={"email_id": self.email_id, "phase": "categorizer"}
        )
        return latency
    
    def start_agent_phase(self) -> None:
        """Mark start of target agent phase"""
        self.agent_start = time.perf_counter()
        self.collector.start_timer("agent")
    
    def end_agent_phase(self) -> float:
        """Mark end of target agent phase"""
        self.agent_end = time.perf_counter()
        latency = self.collector.end_timer("agent")
        self.collector.record_metric(
            "agent_decision_latency",
            latency,
            tags={"email_id": self.email_id, "phase": "agent"}
        )
        return latency
    
    def end_total_phase(self) -> float:
        """Mark end of total processing"""
        self.total_end = time.perf_counter()
        latency = self.total_end - self.total_start
        self.collector.record_metric(
            "task_total_latency",
            latency,
            tags={"email_id": self.email_id}
        )
        return latency
    
    def record_agent_discovery(
        self,
        agent_url: str,
        latency: float,
        source: str = "network"
    ) -> None:
        """Record agent discovery latency"""
        self.agent_discovery_latencies.append(latency)
        self.collector.record_metric(
            "agent_discovery_latency",
            latency,
            tags={"agent_url": agent_url, "source": source, "email_id": self.email_id}
        )
    
    def record_agent_count(self, count: int) -> None:
        """Record number of agents discovered"""
        self.agent_count = count
        self.collector.record_metric(
            "agent_count",
            float(count),
            tags={"email_id": self.email_id}
        )
    
    def record_mcp_retrieval(
        self,
        mcp_url: str,
        latency: float,
        success: bool = True,
        error: Optional[str] = None
    ) -> None:
        """Record MCP retrieval latency"""
        if success:
            self.mcp_retrieval_latencies.append(latency)
            self.collector.record_metric(
                "mcp_retrieval_latency",
                latency,
                tags={"mcp_url": mcp_url, "email_id": self.email_id}
            )
        else:
            self.mcp_failures.append({
                "mcp_url": mcp_url,
                "latency": latency,
                "error": error
            })
            self.collector.record_metric(
                "mcp_retrieval_failure_latency",
                latency,
                tags={"mcp_url": mcp_url, "error": error or "unknown", "email_id": self.email_id}
            )
    
    def record_agent_card_fetch(
        self,
        agent_url: str,
        latency: float,
        source: str = "network"
    ) -> None:
        """Record agent card fetch latency"""
        self.agent_card_fetch_latencies.append(latency)
        self.collector.record_metric(
            "agent_card_fetch_latency",
            latency,
            tags={"agent_url": agent_url, "source": source, "email_id": self.email_id}
        )
    
    def record_task_delegation(
        self,
        agent_url: str,
        latency: float
    ) -> None:
        """Record task delegation latency"""
        self.task_delegation_latencies.append(latency)
        self.collector.record_metric(
            "task_delegation_latency",
            latency,
            tags={"agent_url": agent_url, "email_id": self.email_id}
        )
    
    def record_response_size(self, size: int) -> None:
        """Record response size (proxy for token usage)"""
        self.response_size = size
        self.collector.record_metric(
            "agent_response_size",
            float(size),
            tags={"email_id": self.email_id}
        )
    
    def record_success(self, category: str, agent_name: str) -> None:
        """Record successful processing"""
        self.success = True
        self.collector.record_event(
            "agent_success",
            {
                "email_id": self.email_id,
                "category": category,
                "agent": agent_name
            }
        )
    
    def record_failure(self, error: str, agent_name: Optional[str] = None) -> None:
        """Record failed processing"""
        self.success = False
        self.error = error
        self.collector.record_event(
            "agent_failure",
            {
                "email_id": self.email_id,
                "error": error,
                "agent": agent_name or "unknown"
            }
        )
    
    def get_summary(self) -> Dict[str, Any]:
        """Get metrics summary for this email"""
        receiver_latency = (self.receiver_end - self.receiver_start) if self.receiver_start and self.receiver_end else 0
        categorizer_latency = (self.categorizer_end - self.categorizer_start) if self.categorizer_start and self.categorizer_end else 0
        agent_latency = (self.agent_end - self.agent_start) if self.agent_start and self.agent_end else 0
        total_latency = (self.total_end - self.total_start) if self.total_end else 0
        
        # Derived metrics
        network_latency = sum(self.agent_discovery_latencies) + sum(self.mcp_retrieval_latencies) + sum(self.task_delegation_latencies)
        reasoning_time = agent_latency
        system_overhead = total_latency - reasoning_time
        
        return {
            "email_id": self.email_id,
            "trace_id": self.trace_id,
            "success": self.success,
            "error": self.error,
            
            # Core metrics
            "receiver_latency": receiver_latency,
            "categorizer_latency": categorizer_latency,
            "agent_decision_latency": agent_latency,
            "task_total_latency": total_latency,
            
            # Agent discovery
            "agent_discovery_latencies": self.agent_discovery_latencies,
            "agent_discovery_total_latency": sum(self.agent_discovery_latencies),
            "agent_count": self.agent_count,
            
            # MCP metrics
            "mcp_retrieval_latencies": self.mcp_retrieval_latencies,
            "mcp_retrieval_total_latency": sum(self.mcp_retrieval_latencies),
            "mcp_failures": self.mcp_failures,
            
            # Task delegation
            "agent_card_fetch_latencies": self.agent_card_fetch_latencies,
            "agent_card_fetch_total_latency": sum(self.agent_card_fetch_latencies),
            "task_delegation_latencies": self.task_delegation_latencies,
            "task_delegation_total_latency": sum(self.task_delegation_latencies),
            
            # Response metrics
            "response_size": self.response_size,
            
            # Derived metrics
            "network_latency": network_latency,
            "reasoning_time": reasoning_time,
            "system_overhead": system_overhead,
            
            # Raw collector data
            "collector_data": self.collector.get_metrics_dict()
        }


class ExperimentMetricsAggregator:
    """Aggregates metrics across multiple emails"""
    
    def __init__(self, experiment_name: str):
        self.experiment_name = experiment_name
        self.email_metrics: List[EmailProcessingMetrics] = []
        self.start_time = time.perf_counter()
        self.end_time = None
    
    def add_email_metrics(self, metrics: EmailProcessingMetrics) -> None:
        """Add metrics for an email"""
        self.email_metrics.append(metrics)
    
    def finalize(self) -> None:
        """Mark experiment as complete"""
        self.end_time = time.perf_counter()
    
    def get_aggregate_summary(self) -> Dict[str, Any]:
        """Get aggregated metrics across all emails"""
        if not self.email_metrics:
            return {}
        
        summaries = [m.get_summary() for m in self.email_metrics]
        successful = [s for s in summaries if s["success"]]
        failed = [s for s in summaries if not s["success"]]
        
        # Extract latencies
        total_latencies = [s["task_total_latency"] for s in successful]
        receiver_latencies = [s["receiver_latency"] for s in successful]
        categorizer_latencies = [s["categorizer_latency"] for s in successful]
        agent_latencies = [s["agent_decision_latency"] for s in successful]
        network_latencies = [s["network_latency"] for s in successful]
        reasoning_times = [s["reasoning_time"] for s in successful]
        system_overheads = [s["system_overhead"] for s in successful]
        response_sizes = [s["response_size"] for s in successful]
        
        # Agent discovery
        discovery_latencies = []
        for s in successful:
            discovery_latencies.extend(s["agent_discovery_latencies"])
        
        # MCP retrieval
        mcp_latencies = []
        for s in successful:
            mcp_latencies.extend(s["mcp_retrieval_latencies"])
        
        # Task delegation
        delegation_latencies = []
        for s in successful:
            delegation_latencies.extend(s["task_delegation_latencies"])
        
        total_time = self.end_time - self.start_time if self.end_time else 0
        
        def safe_avg(values):
            return sum(values) / len(values) if values else 0
        
        def safe_sum(values):
            return sum(values) if values else 0
        
        def safe_percentile(values, percentile):
            """Calculate percentile (e.g., 95 for P95)"""
            if not values:
                return 0
            sorted_values = sorted(values)
            index = int((percentile / 100.0) * len(sorted_values))
            # Handle edge case where index might be out of bounds
            index = min(index, len(sorted_values) - 1)
            return sorted_values[index]
        
        return {
            "experiment": self.experiment_name,
            "timestamp": datetime.now().isoformat(),
            "total_emails": len(self.email_metrics),
            "successful_emails": len(successful),
            "failed_emails": len(failed),
            "success_rate": len(successful) / len(self.email_metrics) if self.email_metrics else 0,
            "total_experiment_time": total_time,
            
            # Core metrics - aggregated with percentiles
            "task_total_latency": {
                "avg": safe_avg(total_latencies),
                "min": min(total_latencies) if total_latencies else 0,
                "max": max(total_latencies) if total_latencies else 0,
                "p95": safe_percentile(total_latencies, 95),
                "p99": safe_percentile(total_latencies, 99),
                "sum": safe_sum(total_latencies)
            },
            
            "receiver_latency": {
                "avg": safe_avg(receiver_latencies),
                "min": min(receiver_latencies) if receiver_latencies else 0,
                "max": max(receiver_latencies) if receiver_latencies else 0,
                "p95": safe_percentile(receiver_latencies, 95),
                "p99": safe_percentile(receiver_latencies, 99),
                "sum": safe_sum(receiver_latencies)
            },
            
            "categorizer_latency": {
                "avg": safe_avg(categorizer_latencies),
                "min": min(categorizer_latencies) if categorizer_latencies else 0,
                "max": max(categorizer_latencies) if categorizer_latencies else 0,
                "p95": safe_percentile(categorizer_latencies, 95),
                "p99": safe_percentile(categorizer_latencies, 99),
                "sum": safe_sum(categorizer_latencies)
            },
            
            "agent_decision_latency": {
                "avg": safe_avg(agent_latencies),
                "min": min(agent_latencies) if agent_latencies else 0,
                "max": max(agent_latencies) if agent_latencies else 0,
                "p95": safe_percentile(agent_latencies, 95),
                "p99": safe_percentile(agent_latencies, 99),
                "sum": safe_sum(agent_latencies)
            },
            
            # Derived metrics - aggregated with percentiles
            "network_latency": {
                "avg": safe_avg(network_latencies),
                "min": min(network_latencies) if network_latencies else 0,
                "max": max(network_latencies) if network_latencies else 0,
                "p95": safe_percentile(network_latencies, 95),
                "p99": safe_percentile(network_latencies, 99),
                "sum": safe_sum(network_latencies)
            },
            
            "reasoning_time": {
                "avg": safe_avg(reasoning_times),
                "min": min(reasoning_times) if reasoning_times else 0,
                "max": max(reasoning_times) if reasoning_times else 0,
                "p95": safe_percentile(reasoning_times, 95),
                "p99": safe_percentile(reasoning_times, 99),
                "sum": safe_sum(reasoning_times)
            },
            
            "system_overhead": {
                "avg": safe_avg(system_overheads),
                "min": min(system_overheads) if system_overheads else 0,
                "max": max(system_overheads) if system_overheads else 0,
                "p95": safe_percentile(system_overheads, 95),
                "p99": safe_percentile(system_overheads, 99),
                "sum": safe_sum(system_overheads)
            },
            
            # Agent discovery metrics
            "agent_discovery_latency": {
                "avg": safe_avg(discovery_latencies),
                "min": min(discovery_latencies) if discovery_latencies else 0,
                "max": max(discovery_latencies) if discovery_latencies else 0,
                "p95": safe_percentile(discovery_latencies, 95),
                "p99": safe_percentile(discovery_latencies, 99),
                "sum": safe_sum(discovery_latencies),
                "count": len(discovery_latencies)
            },
            
            # MCP retrieval metrics
            "mcp_retrieval_latency": {
                "avg": safe_avg(mcp_latencies),
                "min": min(mcp_latencies) if mcp_latencies else 0,
                "max": max(mcp_latencies) if mcp_latencies else 0,
                "p95": safe_percentile(mcp_latencies, 95),
                "p99": safe_percentile(mcp_latencies, 99),
                "sum": safe_sum(mcp_latencies),
                "count": len(mcp_latencies)
            },
            
            # Task delegation metrics
            "task_delegation_latency": {
                "avg": safe_avg(delegation_latencies),
                "min": min(delegation_latencies) if delegation_latencies else 0,
                "max": max(delegation_latencies) if delegation_latencies else 0,
                "p95": safe_percentile(delegation_latencies, 95),
                "p99": safe_percentile(delegation_latencies, 99),
                "sum": safe_sum(delegation_latencies),
                "count": len(delegation_latencies)
            },
            
            # Response metrics
            "response_size": {
                "avg": safe_avg(response_sizes),
                "min": min(response_sizes) if response_sizes else 0,
                "max": max(response_sizes) if response_sizes else 0,
                "p95": safe_percentile(response_sizes, 95),
                "p99": safe_percentile(response_sizes, 99),
                "sum": safe_sum(response_sizes)
            },
            
            # Throughput
            "throughput_emails_per_second": len(successful) / total_time if total_time > 0 else 0,
            
            # Individual email summaries
            "email_summaries": summaries
        }
