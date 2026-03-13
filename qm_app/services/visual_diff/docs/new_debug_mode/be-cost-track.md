# Backend Cost Tracking Design

## Table of Contents
1. [Overview](#overview)
2. [Data Models](#data-models)
3. [OpenRouter Service Integration](#openrouter-service-integration)
4. [Cost Calculation Logic](#cost-calculation-logic)
5. [Image Analyzer Updates](#image-analyzer-updates)
6. [Database Schema Updates](#database-schema-updates)
7. [Implementation Checklist](#implementation-checklist)

---

## Overview

This document details the cost tracking implementation for visual diff analysis. The system extracts token usage from OpenRouter API responses, calculates costs based on model pricing from `visual_model.yaml`, and stores the metrics in the database.

### Key Components

| Component | Purpose |
|-----------|---------|
| `OpenRouterUsageMetrics` | Data model for token usage and cost metrics |
| `OpenRouterService` | Extended to return usage metrics by default |
| `ImageProcessor/Analyzer` | Extracts and propagates cost metrics |
| Database | Stores `cost_metrics` JSON field |


---
### Data Flow:
OpenRouter API Response
    ↓
OpenRouterUsageMetrics.from_response() → extract tokens
    ↓
calculate_cost_from_config() → compute cost using visual_model.yaml pricing
    ↓
convert_to_image_analysis_result(..., usage_metrics=metrics)
    ↓
ImageAnalysisResult.usage_metrics → stored on result
    ↓
AnalysisResult.get_aggregated_usage_metrics() → aggregate across images
    ↓
save_analysis_report_to_db(..., cost_metrics=aggregated_metrics)

---

## Data Models

### New DataClass: `OpenRouterUsageMetrics`

Add to `qm_app/services/llm/models/open_router_model.py`:

```python
from dataclasses import dataclass
from typing import Optional, Dict, Any


@dataclass
class OpenRouterUsageMetrics:
    """
    Usage metrics extracted from OpenRouter API response.
    
    Used to track detailed cost and performance metrics for vision API calls.
    Extracted from the raw response 'usage' field.
    
    Attributes:
        prompt_tokens: Number of input tokens used (from usage.prompt_tokens)
        completion_tokens: Number of output tokens generated (from usage.completion_tokens)
        total_tokens: Total token usage (from usage.total_tokens)
        response_time_ms: Time taken for API call in milliseconds
        model_used: Name of the vision model used
        input_price_per_m: Input price per million tokens (from config)
        output_price_per_m: Output price per million tokens (from config)
        input_cost_usd: Calculated input cost in USD
        output_cost_usd: Calculated output cost in USD
        estimated_cost_usd: Total estimated API cost in USD
    
    Example usage:
        >>> response = openrouter_service.call_api_sync(payload)
        >>> metrics = OpenRouterUsageMetrics.from_response(response, model="openai/gpt-5.1-codex-mini")
        >>> metrics.calculate_cost(input_price=0.25, output_price=2.0)
        >>> print(f"Total cost: ${metrics.estimated_cost_usd}")
    """
    
    # Token usage (from OpenRouter response)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    
    # Timing
    response_time_ms: int = 0
    
    # Model info
    model_used: str = ""
    
    # Pricing info (from visual_model.yaml)
    input_price_per_m: float = 0.0   # $/million input tokens
    output_price_per_m: float = 0.0  # $/million output tokens
    
    # Cost breakdown
    input_cost_usd: float = 0.0
    output_cost_usd: float = 0.0
    estimated_cost_usd: float = 0.0
    
    def to_dict(self) -> dict:
        """Convert to dict for API response and database storage."""
        return {
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
            'response_time_ms': self.response_time_ms,
            'model_used': self.model_used,
            'input_price_per_m': self.input_price_per_m,
            'output_price_per_m': self.output_price_per_m,
            'input_cost_usd': self.input_cost_usd,
            'output_cost_usd': self.output_cost_usd,
            'estimated_cost_usd': self.estimated_cost_usd,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'OpenRouterUsageMetrics':
        """Create from dict (e.g., from database)."""
        return cls(
            prompt_tokens=data.get('prompt_tokens', 0),
            completion_tokens=data.get('completion_tokens', 0),
            total_tokens=data.get('total_tokens', 0),
            response_time_ms=data.get('response_time_ms', 0),
            model_used=data.get('model_used', ''),
            input_price_per_m=data.get('input_price_per_m', 0.0),
            output_price_per_m=data.get('output_price_per_m', 0.0),
            input_cost_usd=data.get('input_cost_usd', 0.0),
            output_cost_usd=data.get('output_cost_usd', 0.0),
            estimated_cost_usd=data.get('estimated_cost_usd', 0.0),
        )
    
    @classmethod
    def from_response(
        cls, 
        response: Dict[str, Any], 
        model: str = "",
        response_time_ms: int = 0
    ) -> 'OpenRouterUsageMetrics':
        """
        Extract metrics from OpenRouter API response.
        
        The OpenRouter response contains a 'usage' field with token counts:
        {
            "id": "...",
            "model": "...",
            "choices": [...],
            "usage": {
                "prompt_tokens": 2870,
                "completion_tokens": 2922,
                "total_tokens": 5792
            }
        }
        
        Args:
            response: Raw API response dict containing 'usage' field
            model: Model name used for the request (optional, will use response.model if not provided)
            response_time_ms: Time taken for the API call
            
        Returns:
            OpenRouterUsageMetrics instance with token counts populated
        """
        usage = response.get('usage', {}) or {}
        
        return cls(
            prompt_tokens=usage.get('prompt_tokens', 0),
            completion_tokens=usage.get('completion_tokens', 0),
            total_tokens=usage.get('total_tokens', 0),
            response_time_ms=response_time_ms,
            model_used=model or response.get('model', ''),
        )
    
    def calculate_cost(
        self, 
        input_price: float = None, 
        output_price: float = None
    ) -> 'OpenRouterUsageMetrics':
        """
        Calculate estimated cost based on token usage and pricing.
        
        Cost Formula:
        - Input cost = (prompt_tokens / 1,000,000) * input_price
        - Output cost = (completion_tokens / 1,000,000) * output_price
        - Total cost = input_cost + output_cost
        
        Pricing is in $/million tokens. For example:
        - input_price = 0.25 means $0.25 per million input tokens
        - output_price = 2.0 means $2.00 per million output tokens
        
        Args:
            input_price: Price per million input tokens ($/M). If None, uses self.input_price_per_m
            output_price: Price per million output tokens ($/M). If None, uses self.output_price_per_m
        
        Returns:
            self (for method chaining)
            
        Example:
            >>> metrics = OpenRouterUsageMetrics.from_response(response)
            >>> metrics.calculate_cost(input_price=0.25, output_price=2.0)
            >>> # For 2870 prompt tokens and 2922 completion tokens:
            >>> # Input cost = (2870 / 1,000,000) * 0.25 = $0.0007175
            >>> # Output cost = (2922 / 1,000,000) * 2.0 = $0.005844
            >>> # Total = $0.0065615
        """
        # Use provided prices or fall back to stored prices
        inp_price = input_price if input_price is not None else self.input_price_per_m
        out_price = output_price if output_price is not None else self.output_price_per_m
        
        # Store the prices used
        self.input_price_per_m = inp_price
        self.output_price_per_m = out_price
        
        # Calculate costs (price is per million tokens)
        self.input_cost_usd = (self.prompt_tokens / 1_000_000) * inp_price
        self.output_cost_usd = (self.completion_tokens / 1_000_000) * out_price
        self.estimated_cost_usd = round(self.input_cost_usd + self.output_cost_usd, 8)
        
        return self
    
    def load_pricing_from_config(self, model_name: str = None) -> 'OpenRouterUsageMetrics':
        """
        Load pricing from visual_model.yaml config for the specified model.
        
        Reads the input_price and output_price from config/visual_model.yaml:
        
        models:
        - name: "openai/gpt-5.1-codex-mini"
          price: "0.25"
          input_price: "0.25"
          output_price: "2"
        
        Args:
            model_name: Model name to look up. If None, uses self.model_used
            
        Returns:
            self (for method chaining)
        """
        from qm_app.services.configuration_service.configuration_service import ConfigurationService
        
        model = model_name or self.model_used
        if not model:
            return self
        
        try:
            config_service = ConfigurationService()
            config = config_service.get_config('visual_model')
            
            if not config:
                return self
            
            models = config.get('models', [])
            for model_config in models:
                if model_config.get('name') == model:
                    # Read prices from config (stored as strings, convert to float)
                    self.input_price_per_m = float(model_config.get('input_price', 0))
                    self.output_price_per_m = float(model_config.get('output_price', 0))
                    break
                    
        except Exception:
            # Fall back to default pricing if config read fails
            pass
        
        return self
    
    def calculate_cost_from_config(self, model_name: str = None) -> 'OpenRouterUsageMetrics':
        """
        Load pricing from config and calculate cost.
        
        Convenience method that combines load_pricing_from_config() and calculate_cost().
        
        Args:
            model_name: Model name to look up. If None, uses self.model_used
            
        Returns:
            self (for method chaining)
            
        Example:
            >>> metrics = OpenRouterUsageMetrics.from_response(response, model="openai/gpt-5.1-codex-mini")
            >>> metrics.calculate_cost_from_config()
            >>> print(f"Cost: ${metrics.estimated_cost_usd:.6f}")
        """
        return self.load_pricing_from_config(model_name).calculate_cost()
```

---

## OpenRouter Service Integration

### Updated Response Format

The `OpenRouterService._convert_response_to_dict()` method already returns usage metrics in its response:

```python
# In qm_app/services/llm/openrouter_service.py (line 193-214)
def _convert_response_to_dict(self, completion) -> Dict[str, Any]:
    """Convert OpenAI completion object to dictionary"""
    # ... error checking ...
    return {
        "id": completion.id,
        "object": completion.object,
        "created": completion.created,
        "model": completion.model,
        "choices": [...],
        "usage": {
            "prompt_tokens": completion.usage.prompt_tokens,
            "completion_tokens": completion.usage.completion_tokens,
            "total_tokens": completion.usage.total_tokens
        } if completion.usage else None
    }
```

### Add Helper Method to OpenRouterService

Add a method to `OpenRouterService` to return usage metrics:

```python
# Add to qm_app/services/llm/openrouter_service.py

def extract_usage_metrics(
    self, 
    response: Dict[str, Any],
    response_time_ms: int = 0
) -> 'OpenRouterUsageMetrics':
    """
    Extract usage metrics from API response.
    
    Args:
        response: Response dict from call_api_sync or call_api_async
        response_time_ms: Time taken for the API call
        
    Returns:
        OpenRouterUsageMetrics instance with token counts and costs calculated
    """
    from qm_app.services.llm.models.open_router_model import OpenRouterUsageMetrics
    
    metrics = OpenRouterUsageMetrics.from_response(
        response=response,
        model=self.model,
        response_time_ms=response_time_ms
    )
    
    # Calculate cost from config
    metrics.calculate_cost_from_config()
    
    return metrics
```

### Updated API Call Flow

When calling the OpenRouter API:

```python
import time

# Measure response time
start_time = time.time()
response = openrouter_service.call_api_sync(payload)
response_time_ms = int((time.time() - start_time) * 1000)

# Extract usage metrics with cost calculation
metrics = openrouter_service.extract_usage_metrics(response, response_time_ms)

# The response already contains usage data:
# response['usage'] = {
#     'prompt_tokens': 2870,
#     'completion_tokens': 2922,
#     'total_tokens': 5792
# }

# metrics now contains:
# - prompt_tokens: 2870
# - completion_tokens: 2922
# - total_tokens: 5792
# - response_time_ms: <actual time>
# - model_used: "openai/gpt-5.1-codex-mini"
# - input_price_per_m: 0.25
# - output_price_per_m: 2.0
# - input_cost_usd: 0.0007175
# - output_cost_usd: 0.005844
# - estimated_cost_usd: 0.0065615
```

---

## Cost Calculation Logic

### Pricing Configuration

Pricing is configured in `config/visual_model.yaml`:

```yaml
models:
- name: "openai/gpt-5.1-codex-mini"
  price: "0.25"           # Legacy field (average price)
  input_price: "0.25"     # Price per million input tokens in USD
  output_price: "2"       # Price per million output tokens in USD
```

### Calculation Formula

```
Input Cost  = (prompt_tokens / 1,000,000) × input_price
Output Cost = (completion_tokens / 1,000,000) × output_price
Total Cost  = Input Cost + Output Cost
```

### Example Calculation

For a response with:
- `prompt_tokens`: 2870
- `completion_tokens`: 2922
- `input_price`: 0.25 ($/M)
- `output_price`: 2.0 ($/M)

```
Input Cost  = (2870 / 1,000,000) × 0.25 = $0.0007175
Output Cost = (2922 / 1,000,000) × 2.0  = $0.005844
Total Cost  = $0.0007175 + $0.005844    = $0.0065615
```

---

## Image Analyzer Updates

### Update ImageAnalysisResult Data Model

The `_analyze_with_vision_service` method returns `ImageAnalysisResult`. Add `usage_metrics` field to store cost tracking data.

Update `ImageAnalysisResult` in `qm_app/services/visual_diff/data_model.py`:

```python
from typing import Optional, Any
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ImageAnalysisResult:
    """Analysis result for a single image model with cost tracking."""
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
    
    # NEW: Cost tracking (optional, populated by ImageProcessor)
    usage_metrics: Optional[any] = None  # OpenRouterUsageMetrics
    
    def get_usage_metrics_dict(self) -> Optional[dict]:
        """Get usage metrics as dict for serialization."""
        if self.usage_metrics:
            return self.usage_metrics.to_dict()
        return None
```

### Update convert_to_image_analysis_result Helper

Update the helper function in `qm_app/services/visual_diff/image_analyzer/image_processor_helper.py` to accept and include `usage_metrics`:

```python
from typing import Dict, Any, Optional
from qm_app.services.visual_diff.data_model import (
    ImageModel, ImageAnalysisResult, DifferenceDetail,
    DifferenceCategory, SeverityLevel
)


def convert_to_image_analysis_result(
    image_model: ImageModel,
    parsed_response: Dict[str, any],
    raw_response: str,
    analysis_time: int,
    vision_model: str,
    usage_metrics: Optional[any] = None  # NEW parameter
) -> ImageAnalysisResult:
    """
    Convert parsed vision API response to ImageAnalysisResult.
    
    Args:
        image_model: The image model being analyzed
        parsed_response: Parsed JSON response from vision API
        raw_response: Raw response string for debugging
        analysis_time: Time taken for analysis in milliseconds
        vision_model: Name of the vision model used
        usage_metrics: Optional OpenRouterUsageMetrics for cost tracking  # NEW
        
    Returns:
        ImageAnalysisResult with all fields populated including usage_metrics
    """
    differences = [
        DifferenceDetail(
            category=DifferenceCategory[diff.get('category', 'RENDERING_ISSUE')] 
                if 'category' in diff else DifferenceCategory.RENDERING_ISSUE,
            confidence=float(diff.get('confidence', 0.0)),
            location_description=diff.get('location_description', ''),
            screenshot_name=image_model.screenshot_name,
            location_bounds=diff.get('location_bounds'),
            baseline_value=diff.get('baseline_value'),
            current_value=diff.get('current_value'),
            summary=diff.get('summary', '')
        ) for diff in parsed_response.get('differences', [])
    ]
    
    severity = SeverityLevel[parsed_response.get('severity', 'MEDIUM').upper()] \
        if 'severity' in parsed_response else SeverityLevel.MEDIUM
    total_diffs = parsed_response.get('total_differences', len(differences))
    raw_likely_passed = parsed_response.get('test_likely_passed', False)
    has_production_expected = any(
        diff.category == DifferenceCategory.PRODUCTION_EXPECTED_CHANGE 
        for diff in differences
    )
    test_likely_passed = has_production_expected or raw_likely_passed
    needs_human_review = has_production_expected or parsed_response.get(
        'needs_human_review', not test_likely_passed
    )
    
    return ImageAnalysisResult(
        image_model=image_model,
        differences=differences,
        total_differences=total_diffs,
        severity=severity,
        test_likely_passed=test_likely_passed,
        needs_human_review=needs_human_review,
        vision_model=vision_model,
        vision_analysis_time=analysis_time,
        raw_response=raw_response,
        usage_metrics=usage_metrics  # NEW: Include usage metrics
    )
```

### Update ImageProcessor._analyze_with_vision_service

Update `qm_app/services/visual_diff/image_analyzer/image_processor.py` to capture usage metrics and pass to the helper:

```python
import time
from qm_app.services.llm.models.open_router_model import OpenRouterUsageMetrics


class ImageProcessor:
    """Image processor with cost tracking."""
    
    async def _analyze_with_vision_service(
        self,
        test_id: str,
        scenario: str,
        image_model: ImageModel
    ) -> ImageAnalysisResult:
        """
        Analyze image using VisionAPIService with cost tracking.
        
        This method:
        1. Prepares prompt using V2 or legacy method based on config
        2. Builds images list (including reference images for feature mode)
        3. Calls VisionAPIService for API interaction
        4. Extracts usage metrics from response
        5. Parses response into ImageAnalysisResult with usage_metrics
        
        Args:
            test_id: Test case ID for context
            scenario: Test scenario for context
            image_model: Image model being analyzed
            
        Returns:
            ImageAnalysisResult object with usage_metrics populated
        """
        start_time = time.time()
        
        # Prepare prompt and images
        prompt = self._prepare_prompt(test_id, scenario, image_model)
        images = self._prepare_images_list(image_model)
        
        try:
            # Call VisionAPIService
            logger.info(
                f"Analyzing {image_model.screenshot_name} "
                f"(mode={self.analysis_mode}, images={len(images)})"
            )
            response = await self.vision_api_service.analyze_images(
                prompt=prompt,
                images=images,
                temperature=0.0,
                max_tokens=5000,
                cache_enabled=self.cache_enabled
            )
            
            # Extract response data
            response_data = response.get('raw_response', {})
            analysis_time = int((time.time() - start_time) * 1000)
            
            # NEW: Extract usage metrics from response
            usage_metrics = OpenRouterUsageMetrics.from_response(
                response=response_data,
                model=self.vision_model,
                response_time_ms=analysis_time
            )
            # Calculate cost from config
            usage_metrics.calculate_cost_from_config()
            
            # Parse and return result with usage_metrics
            parsed_response = parse_analysis_response(response_data)
            raw_response = json.dumps(response_data, indent=2)
            
            result = convert_to_image_analysis_result(
                image_model,
                parsed_response,
                raw_response,
                analysis_time,
                self.vision_model,
                usage_metrics=usage_metrics  # NEW: Pass usage metrics
            )
            
            if result.total_differences > 0 or result.test_likely_passed is False:
                logger.info(
                    f"Found {result.total_differences} differences in "
                    f"{image_model.screenshot_name}"
                )
            
            logger.info(f"Successfully analyzed {image_model.screenshot_name}")
            return result
            
        except Exception as e:
            # Create error result (no usage metrics on error)
            logger.error(
                f"Vision API analysis failed for {image_model.screenshot_name}: {str(e)}"
            )
            analysis_time = int((time.time() - start_time) * 1000)
            error_result = ImageAnalysisResult(
                image_model=image_model,
                differences=[],
                total_differences=0,
                severity=SeverityLevel.HIGH,
                test_likely_passed=None,
                vision_model=self.vision_model,
                vision_analysis_time=analysis_time,
                raw_response=str(e),
                error_message=f"Vision API failed: {str(e)}",
                usage_metrics=None  # No metrics on error
            )
            return error_result
```

### Propagating Usage Metrics to AnalysisResult

When aggregating `ImageAnalysisResult` into `AnalysisResult`, the usage metrics should be aggregated:

```python
@dataclass
class AnalysisResult:
    """Complete analysis result for a test case (aggregated from multiple images)."""
    test_case: TestCase
    image_results: List[ImageAnalysisResult] = field(default_factory=list)
    differences: List[DifferenceDetail] = field(default_factory=list)
    total_differences: int = 0
    severity: Optional[SeverityLevel] = None
    test_likely_passed: Optional[bool] = None
    needs_human_review: Optional[bool] = None
    vision_model: str = "qwen/qwen3-vl-8b-instruct"
    vision_analysis_time: Optional[int] = None
    raw_response: Optional[str] = None
    analyzed_at: datetime = field(default_factory=datetime.now)
    error_message: Optional[str] = None
    
    # NEW: Aggregated usage metrics from all image results
    usage_metrics: Optional[any] = None  # Aggregated OpenRouterUsageMetrics
    
    def get_aggregated_usage_metrics(self) -> Optional[dict]:
        """
        Aggregate usage metrics from all image results.
        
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
        
        return {
            'prompt_tokens': total_prompt_tokens,
            'completion_tokens': total_completion_tokens,
            'total_tokens': total_prompt_tokens + total_completion_tokens,
            'response_time_ms': total_response_time,
            'model_used': model_used,
            'estimated_cost_usd': round(total_cost, 8),
            'image_count': len(self.image_results),
        }
```

---

## Database Schema Updates

### Update VisualDiffAnalysisReport Model

Add `cost_metrics` field to store usage and cost data:

```python
# In qm_app/models/visual_diff_models.py

class VisualDiffAnalysisReport(models.Model):
    # ... existing fields ...
    
    # Cost tracking field
    cost_metrics = models.JSONField(
        null=True,
        blank=True,
        help_text="Cost and usage metrics from vision API call"
    )
    
    # Example stored data:
    # {
    #     "prompt_tokens": 2870,
    #     "completion_tokens": 2922,
    #     "total_tokens": 5792,
    #     "response_time_ms": 3245,
    #     "model_used": "openai/gpt-5.1-codex-mini",
    #     "input_price_per_m": 0.25,
    #     "output_price_per_m": 2.0,
    #     "input_cost_usd": 0.0007175,
    #     "output_cost_usd": 0.005844,
    #     "estimated_cost_usd": 0.0065615
    # }
```

### Database Migration

Generate and apply migration:

```bash
# Generate migration
python manage.py makemigrations qm_app --name add_cost_metrics_field

# Migration file will look like:
# migrations/xxxx_add_cost_metrics_field.py

from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('qm_app', 'previous_migration'),
    ]

    operations = [
        migrations.AddField(
            model_name='visualdiffanalysisreport',
            name='cost_metrics',
            field=models.JSONField(
                blank=True,
                help_text='Cost and usage metrics from vision API call',
                null=True
            ),
        ),
    ]


# Apply migration
python manage.py migrate qm_app
```

### Update db_utils.py

Update the save function to include cost metrics:

```python
# In qm_app/services/visual_diff/db_utils.py

def save_analysis_report_to_db(
    jenkins_url: str,
    statistics: dict,
    vision_model: str,
    analysis_mode: str = 'standard',
    feature_context: dict = None,
    cost_metrics: dict = None,  # NEW parameter
) -> Optional[int]:
    """
    Save analysis report to database with cost metrics.
    
    Args:
        jenkins_url: Jenkins job URL
        statistics: Report statistics
        vision_model: Vision model used
        analysis_mode: Analysis mode (standard, regression, feature_change, debug)
        feature_context: Feature context data (for feature_change/debug modes)
        cost_metrics: Cost and usage metrics from OpenRouterUsageMetrics.to_dict()
        
    Returns:
        Report ID if saved successfully, None otherwise
    """
    from qm_app.models import VisualDiffAnalysisReport
    
    try:
        report = VisualDiffAnalysisReport.objects.create(
            jenkins_url=jenkins_url,
            statistics=statistics,
            vision_model=vision_model,
            analysis_mode=analysis_mode,
            feature_context=feature_context,
            cost_metrics=cost_metrics,  # Save cost metrics
        )
        return report.id
    except Exception as e:
        logger.error(f"Failed to save report: {e}")
        return None
```

### Update Analyzer to Save Cost Metrics

In the analyzer (e.g., `DebugModeAnalyzer`), save cost metrics after analysis:

```python
# In debug_analyzer.py or visual_diff_analyzer.py

async def analyze(self) -> Dict:
    # ... perform analysis ...
    
    # Extract cost metrics from analysis result
    cost_metrics = None
    if hasattr(analysis_result, 'usage_metrics') and analysis_result.usage_metrics:
        cost_metrics = analysis_result.usage_metrics.to_dict()
    
    # Save to database with cost metrics
    report_id = save_analysis_report_to_db(
        jenkins_url=self.jenkins_url or f"debug://{self.task_id}",
        statistics=summary_report,
        vision_model=self.vision_model,
        analysis_mode=self.analysis_mode,
        feature_context=self.feature_context,
        cost_metrics=cost_metrics,  # Include cost metrics
    )
    
    return {
        'status': 'success',
        'report_id': report_id,
        'cost_metrics': cost_metrics,
        # ... other fields ...
    }
```

---

## Implementation Checklist

### Phase 1: Data Models
- [ ] Add `OpenRouterUsageMetrics` dataclass to `qm_app/services/llm/models/open_router_model.py`
- [ ] Add `from_response()` class method
- [ ] Add `calculate_cost()` method with formula: `(tokens / 1M) * price`
- [ ] Add `load_pricing_from_config()` method to read from `visual_model.yaml`
- [ ] Add `calculate_cost_from_config()` convenience method

### Phase 2: OpenRouter Service
- [ ] Add `extract_usage_metrics()` method to `OpenRouterService`
- [ ] Ensure `_convert_response_to_dict()` always returns `usage` field

### Phase 3: Image Analyzer
- [ ] Update `ImageProcessor._analyze_with_vision_service()` to capture response time
- [ ] Create `OpenRouterUsageMetrics` from response after API call
- [ ] Calculate cost using config pricing
- [ ] Attach `usage_metrics` to `AnalysisResult`
- [ ] Add `usage_metrics` field to `AnalysisResult` dataclass

### Phase 4: Database
- [ ] Add `cost_metrics` JSONField to `VisualDiffAnalysisReport` model
- [ ] Create and apply database migration
- [ ] Update `save_analysis_report_to_db()` to accept and save `cost_metrics`

### Phase 5: Analyzer Updates
- [ ] Update `DebugModeAnalyzer` to extract and save cost metrics
- [ ] Update standard `VisualDiffAnalyzer` to support cost tracking
- [ ] Return `cost_metrics` in analysis response

### Phase 6: Testing
- [ ] Unit test `OpenRouterUsageMetrics.from_response()`
- [ ] Unit test `OpenRouterUsageMetrics.calculate_cost()` formula accuracy
- [ ] Unit test config loading from `visual_model.yaml`
- [ ] Integration test cost metrics in analysis flow
- [ ] Verify cost metrics are saved to database correctly

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Initial cost tracking design |
