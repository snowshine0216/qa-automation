"""
Visual Diff Analyzer - Data Models
Core data structures for visual difference analysis
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict

# Import VisualDiffAnalysisMode from prompt_templates (reuse existing enum)
from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode


class ReportType(Enum):
    """Supported test report types"""
    EXTENT_REPORT = "extent"
    HTML_REPORT = "html"
    ALLURE_REPORT = "allure"
    UNKNOWN = "unknown"


@dataclass
class JobInfo:
    """Jenkins job information"""
    job_name: str
    job_url: str
    status: str  # SUCCESS, FAILURE, UNSTABLE
    last_failed_build: Optional[int] = None
    last_failed_url: Optional[str] = None


@dataclass
class ImageModel:
    """Individual image model for baseline, current, and mismatch images

    This model supports both MinIO S3 storage and data URI fallback:
    - *_image_element: Presigned URLs for report rendering (HTML templates)
    - *_data_uri: Base64 data URIs for vision API (AI analysis)
    - *_minio_key: Object keys for regenerating presigned URLs later
    """
    screenshot_name: str  # Extracted from image URL (e.g., "screenshot1.png")

    # Original URLs (internal Jenkins URLs)
    baseline_image_url: Optional[str] = None
    current_image_url: Optional[str] = None
    mismatch_image_url: Optional[str] = None

    # Presigned URLs (for display/report rendering)
    baseline_image_element: Optional[str] = None  # MinIO presigned URL or data URI
    current_image_element: Optional[str] = None   # MinIO presigned URL or data URI
    mismatch_image_element: Optional[str] = None  # MinIO presigned URL or data URI

    # Data URIs (for vision API analysis)
    baseline_data_uri: Optional[str] = None  # Base64 data URI for vision API
    current_data_uri: Optional[str] = None   # Base64 data URI for vision API
    mismatch_data_uri: Optional[str] = None  # Base64 data URI for vision API

    # MinIO object keys (for future retrieval/regeneration)
    baseline_minio_key: Optional[str] = None
    current_minio_key: Optional[str] = None
    mismatch_minio_key: Optional[str] = None


@dataclass
class TestCase:
    """Test case data model"""
    test_id: str
    scenario: str
    test_url: str
    match_result: str  # Fail/Pass
    compare_result: str  # Fail/Pass
    images: List[ImageModel] = field(default_factory=list)  # List of image models
    report_type: ReportType = ReportType.UNKNOWN
    timestamp: datetime = field(default_factory=datetime.now)
    group_name: str = ''  # Job name this test belongs to


@dataclass
class TestGroup:
    """Group of test cases from the same CI job"""
    group_name: str  # Job name (e.g., Library_Phone_AcceptanceTest)
    group_url: str  # Job URL
    test_cases: List[TestCase] = field(default_factory=list)
    report_type: ReportType = ReportType.UNKNOWN
    timestamp: datetime = field(default_factory=datetime.now)
    jobs: List['JobInfo'] = field(default_factory=list)  # List of downstream jobs (for pipeline builds)


@dataclass
class JenkinsCredentials:
    """Jenkins authentication credentials"""
    username: str
    password: Optional[str] = ''  # Jenkins API token or password
    api_token: Optional[str] = ''
    auth_type: str = "basic"  # basic, token, or session


class DifferenceCategory(Enum):
    """Visual difference categories identified by AI analysis"""
    TEXT_CHANGE = "TEXT_CHANGE"
    NUMBER_FORMAT = "NUMBER_FORMAT"
    DATE_FORMAT = "DATE_FORMAT"
    COLOR_DEVIATION = "COLOR_DEVIATION"
    LAYOUT_SHIFT = "LAYOUT_SHIFT"
    CHART_VALUE_ANOMALY = "CHART_VALUE_ANOMALY"
    INTERACTIVE_CONTROL_STATE = "INTERACTIVE_CONTROL_STATE"
    MISSING_ELEMENT = "MISSING_ELEMENT"
    EXTRA_ELEMENT = "EXTRA_ELEMENT"
    RENDERING_ISSUE = "RENDERING_ISSUE"
    PRODUCTION_EXPECTED_CHANGE = "PRODUCTION_EXPECTED_CHANGE"


class SeverityLevel(Enum):
    """Severity levels for visual differences"""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass
class DifferenceDetail:
    """Individual difference identified in visual comparison"""
    category: DifferenceCategory
    confidence: float  # 0.0 to 1.0
    location_description: str
    screenshot_name: str = ""  # Screenshot filename where difference was found
    location_bounds: Optional[str] = None  # e.g., "x:100,y:200,w:50,h:30"
    baseline_value: Optional[str] = None
    current_value: Optional[str] = None
    summary: str = ""


@dataclass
class ImageAnalysisResult:
    """Analysis result for a single image model with cost tracking"""
    image_model: ImageModel
    differences: List[DifferenceDetail] = field(default_factory=list)
    total_differences: int = 0
    severity: Optional[SeverityLevel] = None
    test_likely_passed: Optional[bool] = None
    needs_human_review: Optional[bool] = None
    vision_model: str = "qwen/qwen3-vl-8b-instruct"
    vision_analysis_time: Optional[int] = None  # milliseconds
    raw_response: Optional[str] = None
    analyzed_at: datetime = field(default_factory=datetime.now)
    error_message: Optional[str] = None

    # Cost tracking (optional, populated by ImageProcessor)
    usage_metrics: Optional[any] = None  # OpenRouterUsageMetrics

    def get_usage_metrics_dict(self) -> Optional[dict]:
        """Get usage metrics as dict for serialization."""
        if self.usage_metrics:
            return self.usage_metrics.to_dict()
        return None


@dataclass
class AnalysisResult:
    """Complete analysis result for a test case (aggregated from multiple images)"""
    test_case: TestCase
    image_results: List[ImageAnalysisResult] = field(default_factory=list)  # Results for each image
    differences: List[DifferenceDetail] = field(default_factory=list)  # Aggregated differences
    total_differences: int = 0
    severity: Optional[SeverityLevel] = None
    test_likely_passed: Optional[bool] = None
    needs_human_review: Optional[bool] = None
    vision_model: str = "qwen/qwen3-vl-8b-instruct"
    vision_analysis_time: Optional[int] = None  # milliseconds
    raw_response: Optional[str] = None
    analyzed_at: datetime = field(default_factory=datetime.now)
    error_message: Optional[str] = None

    # Aggregated usage metrics from all image results
    usage_metrics: Optional[any] = None  # Aggregated OpenRouterUsageMetrics

    def get_aggregated_usage_metrics(self) -> Optional[dict]:
        """
        Aggregate usage metrics from all image results and update self.usage_metrics.

        This method:
        1. Aggregates metrics from all image_results
        2. Updates self.usage_metrics with the aggregated dict
        3. Returns the aggregated dict

        Note: self.usage_metrics is typed as Optional[any], so it can store either:
        - An OpenRouterUsageMetrics object (for single image)
        - A dict (for aggregated results)

        Returns:
            Dict with aggregated token counts and costs, or None if no metrics
        """
        if not self.image_results:
            return None

        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0
        total_response_time = 0
        model_used = ""

        for img_result in self.image_results:
            if img_result.usage_metrics:
                metrics = img_result.usage_metrics
                total_prompt_tokens += metrics.prompt_tokens
                total_completion_tokens += metrics.completion_tokens
                total_cost += metrics.estimated_cost_usd
                total_response_time += metrics.response_time_ms
                if not model_used:
                    model_used = metrics.model_used

        if total_prompt_tokens == 0 and total_completion_tokens == 0:
            return None

        aggregated_dict = {
            'prompt_tokens': total_prompt_tokens,
            'completion_tokens': total_completion_tokens,
            'total_tokens': total_prompt_tokens + total_completion_tokens,
            'response_time_ms': total_response_time,
            'model_used': model_used,
            'estimated_cost_usd': round(total_cost, 8),
            'image_count': len(self.image_results),
        }

        # UPDATE: Store aggregated dict in self.usage_metrics
        self.usage_metrics = aggregated_dict

        return aggregated_dict


@dataclass
class GroupAnalysisResult:
    """Analysis results grouped by test group (CI job)"""
    test_group: TestGroup
    analysis_results: List[AnalysisResult] = field(default_factory=list)
    total_tests: int = 0
    total_differences: int = 0
    tests_with_issues: int = 0
    tests_passed: int = 0
    needs_human_review: int = 0  # Tests that passed but need human review
    overall_severity: Optional[SeverityLevel] = None
    analyzed_at: datetime = field(default_factory=datetime.now)


class OverallSeverityLevel(Enum):
    """Overall severity levels for summary analysis"""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass
class CategoryFailureDetail:
    """Detailed failure information for a specific category"""
    group_name: str
    test_case_name: str
    image_name: str
    screenshot_name: str  # The actual screenshot filename
    location_description: str = ""
    confidence: float = 0.0


@dataclass
class CategoryDistribution:
    """Category distribution statistics"""
    category: DifferenceCategory
    count: int
    affected_tests: List[str] = field(default_factory=list)  # Test IDs
    affected_groups: List[str] = field(default_factory=list)  # Group names
    percentage: float = 0.0
    failure_details: List[CategoryFailureDetail] = field(default_factory=list)  # Detailed failure information


@dataclass
class RootCause:
    """Root cause analysis result"""
    cause_description: str
    affected_categories: List[DifferenceCategory] = field(default_factory=list)
    affected_test_count: int = 0
    affected_groups: List[str] = field(default_factory=list)  # Group names
    confidence: float = 0.0


@dataclass
class PriorityRecommendation:
    """Priority recommendation for fixing issues"""
    priority: int  # 1 = highest priority
    title: str
    description: str
    affected_tests: List[str] = field(default_factory=list)
    affected_groups: List[str] = field(default_factory=list)  # Group names
    estimated_impact: str = ""  # e.g., "HIGH", "MEDIUM", "LOW"


@dataclass
class GroupSummary:
    """Summary statistics for a test group"""
    group_name: str
    group_url: str
    total_tests: int
    tests_with_issues: int
    tests_passed: int
    total_differences: int
    severity: OverallSeverityLevel
    category_distribution: List[CategoryDistribution] = field(default_factory=list)


@dataclass
class GroupedStatistics:
    """Comprehensive grouped statistics data model"""
    total_tests: int
    failed_tests: int
    passed_tests: int
    total_differences: int
    total_groups: int
    needs_review_tests: int = 0  # Tests that passed but need human review
    category_counts: Dict[str, int] = field(default_factory=dict)
    category_tests: Dict[str, List[str]] = field(default_factory=dict)
    category_groups: Dict[str, List[str]] = field(default_factory=dict)
    category_details: Dict[str, List[CategoryFailureDetail]] = field(default_factory=dict)  # Category -> detailed failures
    severity_distribution: Dict[str, int] = field(default_factory=dict)
    group_stats: List[Dict] = field(default_factory=list)
    analyzed_at: datetime = field(default_factory=datetime.now)
    cost_metrics: Optional[Dict] = None  # NEW: Aggregated cost metrics from all tests


@dataclass
class SummaryReport:
    """Summary report data model for GPT-4o analysis results"""
    report_url: str
    total_analyzed: int
    total_differences_found: int
    tests_with_issues: int
    tests_passed: int
    total_groups: int = 0  # Number of test groups
    group_summaries: List[GroupSummary] = field(default_factory=list)  # Per-group statistics
    category_distribution: List[CategoryDistribution] = field(default_factory=list)
    root_cause_analysis: List[RootCause] = field(default_factory=list)
    priority_recommendations: List[PriorityRecommendation] = field(default_factory=list)
    overall_severity: OverallSeverityLevel = OverallSeverityLevel.LOW
    risk_assessment: str = ""
    summary_model: str = "gpt-4o"
    summary_analysis_time: Optional[int] = None  # milliseconds
    analyzed_at: datetime = field(default_factory=datetime.now)


@dataclass
class FeatureChangeContext:
    """
    Context data for feature change analysis mode.

    When analysis_mode is 'feature_change', this provides additional context
    about expected changes and reference images.

    Attributes:
        change_description: User-provided description of expected changes
        reference_image_urls: List of reference image data URIs (for API call)
        minio_object_keys: List of MinIO object keys (for database storage)
    """
    change_description: str = ""
    reference_image_urls: List[str] = field(default_factory=list)  # Data URIs for vision API
    reference_image_presigned_urls: List[str] = field(default_factory=list)  # Presigned URLs for vision API
    minio_object_keys: List[str] = field(default_factory=list)     # MinIO keys for DB storage

    def is_valid(self) -> bool:
        """Check if feature context has required data."""
        return bool(self.change_description.strip())

    def to_dict(self) -> dict:
        """Convert to dict for API response/request (includes data URIs)."""
        return {
            'change_description': self.change_description,
            'reference_image_urls': self.reference_image_urls,
            'reference_image_presigned_urls': self.reference_image_presigned_urls,
            'minio_object_keys': self.minio_object_keys
        }

    def to_db_dict(self) -> dict:
        """
        Convert to dict for database storage.

        Note: Only stores minio_object_keys, not data URIs (which are large).
        Data URIs can be regenerated from MinIO when needed.
        """
        return {
            'change_description': self.change_description,
            'minio_object_keys': self.minio_object_keys
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'FeatureChangeContext':
        """Create from API request dict."""
        return cls(
            change_description=data.get('change_description', ''),
            reference_image_urls=data.get('reference_image_urls', []),
            reference_image_presigned_urls=data.get('reference_image_presigned_urls', []),
            minio_object_keys=data.get('minio_object_keys', [])
        )

    @classmethod
    def from_db_dict(cls, data: dict) -> 'FeatureChangeContext':
        """
        Create from database record.

        Note: reference_image_urls will be empty; use get_presigned_urls()
        to regenerate displayable URLs from minio_object_keys.
        """
        return cls(
            change_description=data.get('change_description', ''),
            reference_image_urls=[],  # Not stored in DB
            minio_object_keys=data.get('minio_object_keys', [])
        )

    def get_presigned_urls(self) -> 'FeatureChangeContext':
        """
        Generate presigned URLs for reference images and store in instance

        Returns:
            self (for method chaining)
        """
        if not self.minio_object_keys:
            return self

        try:
            from qm_app.services.storage import get_reference_image_storage
            storage = get_reference_image_storage()

            urls = []
            for key in self.minio_object_keys:
                url = storage.get_presigned_url(key, expiry_hours=24)
                if url:
                    urls.append(url)
            self.reference_image_presigned_urls = urls
        except Exception as e:
            # Log but don't fail - URLs are optional for display
            from qm_app.utils.logger import app_logger as logger
            logger.warning(f"Failed to generate presigned URLs: {e}")

        return self

    def get_data_uris(self) -> 'FeatureChangeContext':
        """
        Generate data URIs for reference images and store in instance.

        Returns:
            self (for method chaining)
        """
        if not self.minio_object_keys:
            return self

        try:
            from qm_app.services.storage import get_reference_image_storage
            storage = get_reference_image_storage()

            urls = []
            for key in self.minio_object_keys:
                url = storage.get_data_uri(key)
                if url:
                    urls.append(url)
            self.reference_image_urls = urls
        except Exception as e:
            # Log but don't fail - data URIs can be regenerated later
            from qm_app.utils.logger import app_logger as logger
            logger.warning(f"Failed to generate data URIs: {e}")

        return self


@dataclass
class AnalysisRequest:
    """
    Enhanced analysis request with mode support.
    """
    jenkins_url: str
    analysis_mode: VisualDiffAnalysisMode = VisualDiffAnalysisMode.STANDARD
    vision_model: str = ""
    cache_enabled: bool = True
    username: str = ""
    api_token: str = ""
    max_jobs: Optional[int] = None
    feature_context: Optional[FeatureChangeContext] = None

    def __post_init__(self):
        # Convert string to enum if needed
        if isinstance(self.analysis_mode, str):
            self.analysis_mode = VisualDiffAnalysisMode(self.analysis_mode)

    def to_dict(self) -> dict:
        """Convert to dict for Celery task."""
        result = {
            'jenkins_url': self.jenkins_url,
            'analysis_mode': self.analysis_mode.value,
            'vision_model': self.vision_model,
            'cache_enabled': self.cache_enabled,
            'username': self.username,
            'api_token': self.api_token,
        }
        if self.max_jobs:
            result['max_jobs'] = self.max_jobs
        if self.feature_context:
            result['feature_context'] = self.feature_context.to_dict()
        return result

    def to_db_dict(self) -> dict:
        """Convert to dict for database storage (excludes sensitive data)."""
        result = {
            'jenkins_url': self.jenkins_url,
            'analysis_mode': self.analysis_mode.value,
            'vision_model': self.vision_model,
        }
        if self.feature_context:
            result['feature_context'] = self.feature_context.to_db_dict()
        return result


@dataclass
class DebugAnalysisRequest:
    """
    Request for debug mode analysis (Phase 1 - URL input only for baseline / actual / mismatch image. **For reference image, we still support upload since it's existing behavior**).

    Uses direct image URLs instead of ImageModel for simplicity.
    Reuses FeatureChangeContext for reference images and change description.

    Key differences from AnalysisRequest:
    - No jenkins_url required
    - Direct image URLs (no file upload in Phase 1)
    - Always uses analysis_mode = DEBUG

    Future Enhancement:
        Phase 2+ can add file upload support by introducing MinIO key fields
        alongside URL fields, similar to the existing ImageModel pattern.

    Attributes:
        baseline_image_url: URL for the baseline/expected image
        actual_image_url: URL for the actual/current image
        mismatch_image_url: URL for the mismatch/diff image
        feature_context: Optional FeatureChangeContext for reference images
        test_name: Name for the debug test case
        vision_model: Vision model to use
    """
    baseline_image_url: Optional[str] = None
    actual_image_url: Optional[str] = None
    mismatch_image_url: Optional[str] = None
    feature_context: Optional['FeatureChangeContext'] = None
    test_name: str = "Debug Analysis"
    vision_model: str = "openai/gpt-5.1-codex-mini"
    analysis_mode: 'VisualDiffAnalysisMode' = None  # Always DEBUG for this request type

    def __post_init__(self):
        # Set analysis_mode to DEBUG (import and convert if needed)
        from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode
        self.analysis_mode = VisualDiffAnalysisMode.DEBUG

    def is_valid(self) -> bool:
        """
        Validate debug request.

        Rule: Either (baseline AND actual) OR (mismatch) must be provided.
        """
        has_baseline = bool(self.baseline_image_url)
        has_actual = bool(self.actual_image_url)
        has_mismatch = bool(self.mismatch_image_url)

        return (has_baseline and has_actual) or has_mismatch

    def get_validation_error(self) -> Optional[str]:
        """Get validation error message if invalid."""
        if not self.is_valid():
            return (
                "Either (baseline + actual) or mismatch image URL is required."
            )
        return None

    def to_dict(self) -> dict:
        """Convert to dict for Celery task."""
        result = {
            'baseline_image_url': self.baseline_image_url,
            'actual_image_url': self.actual_image_url,
            'mismatch_image_url': self.mismatch_image_url,
            'test_name': self.test_name,
            'vision_model': self.vision_model,
        }

        if self.feature_context:
            result['feature_context'] = self.feature_context.to_dict()

        return result

    def to_db_dict(self) -> dict:
        """Convert to dict for database storage."""
        result = {
            'baseline_image_url': self.baseline_image_url,
            'actual_image_url': self.actual_image_url,
            'mismatch_image_url': self.mismatch_image_url,
            'test_name': self.test_name,
            'vision_model': self.vision_model,
        }

        if self.feature_context:
            result['feature_context'] = self.feature_context.to_db_dict()

        return result

    @classmethod
    def from_dict(cls, data: dict) -> 'DebugAnalysisRequest':
        """Create from API request dict."""
        feature_context = None
        if data.get('feature_context'):
            feature_context = FeatureChangeContext.from_dict(data['feature_context'])

        return cls(
            baseline_image_url=data.get('baseline_image_url'),
            actual_image_url=data.get('actual_image_url'),
            mismatch_image_url=data.get('mismatch_image_url'),
            feature_context=feature_context,
            test_name=data.get('test_name', 'Debug Analysis'),
            vision_model=data.get('vision_model', 'openai/gpt-5.1-codex-mini'),
        )

    async def process_image_urls(self) -> dict:
        """
        Process image URLs and convert to data URIs for vision API.

        Uses convert_batch_images for efficient batch processing.
        Downloads images from URLs, converts them, and stores in MinIO.

        Returns:
            dict with 'baseline_data_uri', 'actual_data_uri', 'mismatch_data_uri'
                  and corresponding minio_key fields
        """
        from qm_app.services.image_convert_service import ImageConvertService
        from qm_app.utils.logger import app_logger as logger
        import uuid

        convert_service = ImageConvertService(use_minio=True, use_data_uri=True)
        session_id = str(uuid.uuid4())[:12]

        result = {
            'baseline_data_uri': None,
            'actual_data_uri': None,
            'mismatch_data_uri': None,
            'baseline_minio_key': None,
            'actual_minio_key': None,
            'mismatch_minio_key': None,
        }

        # Build image specs for batch processing
        image_specs = []
        url_mapping = [
            ('baseline_image_url', 'baseline'),
            ('actual_image_url', 'actual'),
            ('mismatch_image_url', 'mismatch'),
        ]

        for url_attr, img_type in url_mapping:
            url = getattr(self, url_attr)
            if url:
                image_specs.append({
                    'url': url,
                    'object_key': f"debug/{session_id}/{img_type}.png",
                    'metadata': {'image_type': img_type, 'session_id': session_id}
                })

        if not image_specs:
            logger.warning("No image URLs provided for processing")
            return result

        # Batch convert all images
        try:
            batch_results = await convert_service.convert_batch_images(image_specs)

            # Map results back to result dict
            for spec, conv_result in zip(image_specs, batch_results):
                img_type = spec['metadata']['image_type']
                if conv_result.success:
                    result[f'{img_type}_data_uri'] = conv_result.data_uri
                    result[f'{img_type}_minio_key'] = conv_result.minio_object_key
                else:
                    logger.error(f"Failed to convert {img_type} image: {conv_result.error}")
        except Exception as e:
            logger.error(f"Error in batch image conversion: {e}")

        return result
