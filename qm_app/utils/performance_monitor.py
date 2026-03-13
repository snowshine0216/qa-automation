"""
Performance monitoring utilities for database queries and function execution.
Provides decorators and context managers to help identify performance bottlenecks.
"""

import time
import functools
from typing import Any, Callable, Dict, Optional
from contextlib import contextmanager
from django.db import connection
from django.conf import settings
from qm_app.utils.logger import app_logger


class PerformanceMetrics:
    """Class to collect and store performance metrics"""

    def __init__(self):
        self.metrics: Dict[str, list] = {}

    def add_metric(self, name: str, duration: float, extra_data: Optional[Dict] = None):
        """Add a performance metric"""
        if name not in self.metrics:
            self.metrics[name] = []

        metric = {
            'duration': duration,
            'timestamp': time.time(),
            'extra_data': extra_data or {}
        }
        self.metrics[name].append(metric)

    def get_summary(self, name: str) -> Dict[str, Any]:
        """Get summary statistics for a metric"""
        if name not in self.metrics:
            return {}

        durations = [m['duration'] for m in self.metrics[name]]
        return {
            'count': len(durations),
            'total': sum(durations),
            'average': sum(durations) / len(durations),
            'min': min(durations),
            'max': max(durations),
            'recent': durations[-5:] if len(durations) >= 5 else durations
        }

    def log_summary(self, name: str):
        """Log performance summary"""
        summary = self.get_summary(name)
        if summary:
            app_logger.info(
                f"Performance Summary for {name}: "
                f"Count: {summary['count']}, "
                f"Avg: {summary['average']:.3f}s, "
                f"Min: {summary['min']:.3f}s, "
                f"Max: {summary['max']:.3f}s"
            )


# Global performance metrics instance
performance_metrics = PerformanceMetrics()


def monitor_db_performance(func_name: str = None, log_slow_queries: bool = True, slow_threshold: float = 1.0):
    """
    Decorator to monitor database performance for functions that make database queries.

    Args:
        func_name: Custom name for the function (defaults to actual function name)
        log_slow_queries: Whether to log slow queries
        slow_threshold: Threshold in seconds to consider a query slow
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            name = func_name or f"{func.__module__}.{func.__name__}"

            # Record initial query count
            initial_queries = len(connection.queries) if settings.DEBUG else 0
            start_time = time.time()

            try:
                result = func(*args, **kwargs)
                return result
            finally:
                end_time = time.time()
                duration = end_time - start_time

                # Calculate query information
                query_count = len(connection.queries) - initial_queries if settings.DEBUG else 0

                # Log performance metrics
                extra_data = {'query_count': query_count}
                performance_metrics.add_metric(name, duration, extra_data)

                # Log if slow
                if duration >= slow_threshold and log_slow_queries:
                    app_logger.warning(
                        f"Slow function detected: {name} took {duration:.3f}s "
                        f"with {query_count} database queries"
                    )

                    # Log recent queries if in debug mode
                    if settings.DEBUG and query_count > 0:
                        recent_queries = connection.queries[-query_count:]
                        for i, query in enumerate(recent_queries, 1):
                            query_time = float(query.get('time', 0))
                            if query_time >= 0.1:  # Log queries taking > 100ms
                                app_logger.warning(
                                    f"  Query {i}/{query_count} ({query_time:.3f}s): "
                                    f"{query['sql'][:200]}..."
                                )

                # Log summary every 10 calls
                if len(performance_metrics.metrics.get(name, [])) % 10 == 0:
                    performance_metrics.log_summary(name)

        return wrapper
    return decorator


@contextmanager
def query_performance_context(operation_name: str, log_queries: bool = False):
    """
    Context manager to monitor database query performance for a block of code.

    Args:
        operation_name: Name of the operation being monitored
        log_queries: Whether to log individual SQL queries
    """
    initial_queries = len(connection.queries) if settings.DEBUG else 0
    start_time = time.time()

    try:
        yield
    finally:
        end_time = time.time()
        duration = end_time - start_time
        query_count = len(connection.queries) - initial_queries if settings.DEBUG else 0

        app_logger.info(
            f"Performance: {operation_name} completed in {duration:.3f}s "
            f"with {query_count} database queries"
        )

        # Log individual queries if requested and in debug mode
        if log_queries and settings.DEBUG and query_count > 0:
            recent_queries = connection.queries[-query_count:]
            for i, query in enumerate(recent_queries, 1):
                query_time = float(query.get('time', 0))
                app_logger.debug(
                    f"  Query {i}/{query_count} ({query_time:.3f}s): {query['sql'][:200]}..."
                )

        # Store metrics
        performance_metrics.add_metric(operation_name, duration, {'query_count': query_count})


class DatabasePerformanceLogger:
    """Context manager to capture and analyze database queries"""

    def __init__(self, operation_name: str, warn_threshold: float = 1.0):
        self.operation_name = operation_name
        self.warn_threshold = warn_threshold
        self.start_time = None
        self.initial_query_count = 0

    def __enter__(self):
        self.start_time = time.time()
        self.initial_query_count = len(connection.queries) if settings.DEBUG else 0
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = time.time() - self.start_time
        query_count = len(connection.queries) - self.initial_query_count if settings.DEBUG else 0

        # Log basic performance info
        app_logger.info(
            f"DB Performance [{self.operation_name}]: {duration:.3f}s, {query_count} queries"
        )

        # Warn if slow
        if duration >= self.warn_threshold:
            app_logger.warning(
                f"Slow database operation: {self.operation_name} took {duration:.3f}s"
            )

            # Analyze queries for common performance issues
            if settings.DEBUG and query_count > 0:
                self._analyze_queries(query_count)

    def _analyze_queries(self, query_count: int):
        """Analyze recent queries for performance issues"""
        recent_queries = connection.queries[-query_count:]

        # Look for potential issues
        slow_queries = []
        duplicate_queries = {}

        for query in recent_queries:
            query_time = float(query.get('time', 0))
            sql = query['sql']

            # Track slow queries
            if query_time >= 0.1:  # 100ms threshold
                slow_queries.append((sql[:100], query_time))

            # Track duplicate queries
            sql_hash = hash(sql)
            if sql_hash in duplicate_queries:
                duplicate_queries[sql_hash]['count'] += 1
            else:
                duplicate_queries[sql_hash] = {'sql': sql[:100], 'count': 1}

        # Report findings
        if slow_queries:
            app_logger.warning(f"Found {len(slow_queries)} slow queries:")
            for sql, query_time in slow_queries[:3]:  # Show top 3
                app_logger.warning(f"  {query_time:.3f}s: {sql}...")

        duplicates = [v for v in duplicate_queries.values() if v['count'] > 1]
        if duplicates:
            app_logger.warning(f"Found {len(duplicates)} duplicate query patterns:")
            for dup in duplicates[:3]:  # Show top 3
                app_logger.warning(f"  {dup['count']}x: {dup['sql']}...")


def measure_function_performance(slow_threshold: float = 1.0):
    """
    Simple decorator to measure function execution time.

    Args:
        slow_threshold: Log warning if function takes longer than this (seconds)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                duration = time.time() - start_time
                func_name = f"{func.__module__}.{func.__name__}"

                if duration >= slow_threshold:
                    app_logger.warning(f"Slow function: {func_name} took {duration:.3f}s")
                else:
                    app_logger.debug(f"Function timing: {func_name} took {duration:.3f}s")

        return wrapper
    return decorator


# Convenience functions
def get_performance_summary() -> Dict[str, Any]:
    """Get summary of all performance metrics"""
    summary = {}
    for name in performance_metrics.metrics:
        summary[name] = performance_metrics.get_summary(name)
    return summary


def reset_performance_metrics():
    """Reset all performance metrics"""
    performance_metrics.metrics.clear()


def log_all_performance_summaries():
    """Log summaries for all tracked metrics"""
    for name in performance_metrics.metrics:
        performance_metrics.log_summary(name)
