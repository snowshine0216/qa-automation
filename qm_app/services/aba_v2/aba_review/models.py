from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from datetime import datetime, date


@dataclass
class TestAnalysisReviewData:
    """Dataclass for test analysis review data."""
    id: Optional[int]
    test_id: int
    test_result_id: int
    test_name: Optional[str]
    note_source: Optional[str]
    actual_note_id: Optional[str]
    actual_note_title: Optional[str]
    actual_category_id: Optional[int]
    expected_note_id: Optional[str]
    expected_note_title: Optional[str]
    expected_category_id: Optional[int]
    build_number: Optional[str]
    level_id: Optional[int]
    reason: Optional[str]
    failure_type: int


@dataclass
class TestAnalysisReviewSummary:
    """Dataclass for test analysis review summary."""
    build_number: str
    total_cnt: int = 0
    no_review_cnt: int = 0
    tp_cnt: int = 0
    fp_cnt: int = 0
    fn_cnt: int = 0
    tn_cnt: int = 0
    match_tp_cnt: int = 0
    match_fp_cnt: int = 0
    match_fn_cnt: int = 0
    match_tn_cnt: int = 0
    similar_tp_cnt: int = 0
    similar_fp_cnt: int = 0
    similar_fn_cnt: int = 0
    similar_tn_cnt: int = 0


# ===== ABA User Analytics Data Models =====

# 3.3.1 Aggregated Analytics Models

@dataclass
class DailyAnalyticsSummary:
    """Daily aggregated statistics for ABA report analytics."""
    date: date
    build_number: str
    level_name: str
    total_page_views: int
    unique_sessions: int
    total_interactions: int
    avg_session_duration: float
    bounce_rate: float
    top_clicked_elements: Dict[str, int]

    def __post_init__(self):
        """Validate data after initialization."""
        if self.total_page_views < 0:
            raise ValueError("total_page_views cannot be negative")
        if not (0 <= self.bounce_rate <= 1):
            raise ValueError("bounce_rate must be between 0 and 1")
        if self.avg_session_duration < 0:
            raise ValueError("avg_session_duration cannot be negative")


@dataclass
class SessionAnalytics:
    """Session-based analytics for user behavior tracking."""
    session_id: str
    user_id: str
    start_time: datetime
    end_time: Optional[datetime]
    total_duration: float
    page_views: int
    interactions: int
    reports_viewed: List[str]
    interaction_summary: Dict[str, int]
    exit_type: str  # natural, bounce, timeout

    def __post_init__(self):
        """Validate and calculate derived fields."""
        if self.exit_type not in ['natural', 'bounce', 'timeout']:
            raise ValueError("exit_type must be one of: natural, bounce, timeout")

        # Calculate duration if end_time is provided
        if self.end_time and self.start_time:
            calculated_duration = (self.end_time - self.start_time).total_seconds()
            if abs(calculated_duration - self.total_duration) > 1:  # Allow 1 second tolerance
                self.total_duration = calculated_duration

    @property
    def is_bounce_session(self) -> bool:
        """Check if this is a bounce session (single page view, minimal interaction)."""
        return self.page_views == 1 and self.interactions <= 1 and self.total_duration < 30

    @property
    def engagement_score(self) -> float:
        """Calculate engagement score based on interactions and duration."""
        if self.total_duration == 0:
            return 0.0
        # Score based on interactions per minute and page views
        interactions_per_minute = (self.interactions / self.total_duration) * 60
        return min(10.0, (interactions_per_minute * 2) + (self.page_views * 0.5))


@dataclass
class ReportPerformanceMetrics:
    """Performance metrics for individual ABA reports."""
    build_number: str
    level_name: str
    total_views: int
    unique_viewers: int
    avg_time_on_page: float
    interaction_rate: float
    popular_sections: List[str]
    common_filters: Dict[str, int]
    exit_rate: float

    def __post_init__(self):
        """Validate metrics."""
        if not (0 <= self.exit_rate <= 1):
            raise ValueError("exit_rate must be between 0 and 1")
        if not (0 <= self.interaction_rate <= 100):
            raise ValueError("interaction_rate must be between 0 and 100")
        if self.unique_viewers > self.total_views:
            raise ValueError("unique_viewers cannot exceed total_views")

    @property
    def report_identifier(self) -> str:
        """Get unique report identifier."""
        return f"{self.build_number}_{self.level_name}"

    @property
    def viewer_retention_rate(self) -> float:
        """Calculate viewer retention rate (viewers who return)."""
        if self.total_views == 0:
            return 0.0
        return (self.total_views - self.unique_viewers) / self.total_views

    @property
    def engagement_quality(self) -> str:
        """Categorize engagement quality based on metrics."""
        if self.interaction_rate > 50 and self.avg_time_on_page > 120:
            return "High"
        elif self.interaction_rate > 20 and self.avg_time_on_page > 60:
            return "Medium"
        else:
            return "Low"


# 3.3.2 User Behavior Patterns

@dataclass
class UserBehaviorPattern:
    """Identified user behavior patterns in ABA report usage."""
    pattern_id: str
    pattern_type: str  # sequential, clustered, exploratory
    common_actions: List[str]
    typical_duration: float
    success_indicators: Dict[str, Any]
    drop_off_points: List[str]

    def __post_init__(self):
        """Validate pattern type."""
        valid_types = ['sequential', 'clustered', 'exploratory', 'focused', 'scanning']
        if self.pattern_type not in valid_types:
            raise ValueError(f"pattern_type must be one of: {valid_types}")

    @property
    def pattern_efficiency(self) -> float:
        """Calculate pattern efficiency based on actions and duration."""
        if self.typical_duration == 0:
            return 0.0
        actions_per_minute = (len(self.common_actions) / self.typical_duration) * 60
        return min(10.0, actions_per_minute)

    def get_success_rate(self) -> float:
        """Calculate success rate based on success indicators."""
        total_indicators = len(self.success_indicators)
        if total_indicators == 0:
            return 0.0

        positive_indicators = sum(1 for v in self.success_indicators.values()
                                  if isinstance(v, (int, float)) and v > 0)
        return positive_indicators / total_indicators


@dataclass
class ContentEngagementMetrics:
    """Engagement metrics for specific content elements."""
    content_type: str  # test_name, note, section, filter, modal, button
    content_id: str
    engagement_score: float
    click_through_rate: float
    time_spent: float
    user_feedback_implicit: Dict[str, Any]

    def __post_init__(self):
        """Validate content type and metrics."""
        valid_types = ['test_name', 'note', 'section', 'filter', 'modal', 'button', 'link']
        if self.content_type not in valid_types:
            raise ValueError(f"content_type must be one of: {valid_types}")

        if not (0 <= self.click_through_rate <= 1):
            raise ValueError("click_through_rate must be between 0 and 1")
        if not (0 <= self.engagement_score <= 10):
            raise ValueError("engagement_score must be between 0 and 10")

    @property
    def content_popularity(self) -> str:
        """Categorize content popularity based on engagement metrics."""
        if self.engagement_score >= 8 and self.click_through_rate >= 0.5:
            return "Very Popular"
        elif self.engagement_score >= 6 and self.click_through_rate >= 0.3:
            return "Popular"
        elif self.engagement_score >= 4 and self.click_through_rate >= 0.1:
            return "Moderate"
        else:
            return "Low Interest"

    def get_interaction_quality(self) -> Dict[str, float]:
        """Calculate various interaction quality metrics."""
        return {
            'depth_score': min(10.0, self.time_spent / 30),  # 30 seconds = full score
            'engagement_rate': self.engagement_score,
            'conversion_rate': self.click_through_rate * 100,
            'retention_indicator': self.time_spent * self.click_through_rate
        }


# Additional Analytics Support Models

@dataclass
class AnalyticsTimeRange:
    """Time range configuration for analytics queries."""
    start_date: date
    end_date: date
    granularity: str  # hourly, daily, weekly, monthly

    def __post_init__(self):
        """Validate time range."""
        if self.start_date > self.end_date:
            raise ValueError("start_date cannot be after end_date")
        if self.granularity not in ['hourly', 'daily', 'weekly', 'monthly']:
            raise ValueError("granularity must be one of: hourly, daily, weekly, monthly")

    @property
    def duration_days(self) -> int:
        """Get duration in days."""
        return (self.end_date - self.start_date).days + 1


@dataclass
class AnalyticsFilter:
    """Filter configuration for analytics queries."""
    build_numbers: Optional[List[str]] = None
    level_names: Optional[List[str]] = None
    user_types: Optional[List[str]] = None  # anonymous, identified
    action_types: Optional[List[str]] = None
    ip_ranges: Optional[List[str]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert filter to dictionary for query building."""
        return {k: v for k, v in self.__dict__.items() if v is not None}
