# Quick Start Guide: Jinja2 Template Enhancement

## For Developers: Using the New System

### Basic Usage (Standard Analysis)

```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2
)

# Standard visual diff analysis
prompt = prepare_image_prompt_v2(
    test_id='TEST-001',
    scenario='Login Flow',
    image_model=image_model  # ImageModel with baseline/current/mismatch images
)
```

### Regression Testing Mode

```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2,
    create_regression_context
)

# Strict regression mode - all differences are failures
context = create_regression_context(strict=True)

prompt = prepare_image_prompt_v2(
    test_id='REGRESSION-001',
    scenario='Dashboard Regression',
    image_model=image_model,
    dynamic_context=context
)
```

### Feature Change Validation

```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2,
    create_feature_change_context
)

# Feature change mode - expected changes not flagged as failures
context = create_feature_change_context(
    change_description="""
    Expected changes:
    1. Header background color changed from #336699 to #4488AA
    2. Login button text changed from "Sign In" to "Login"
    """,
    reference_images=['data:image/png;base64,...']  # Optional mockups
)

prompt = prepare_image_prompt_v2(
    test_id='FEATURE-001',
    scenario='Header Redesign',
    image_model=image_model,
    dynamic_context=context
)
```

### Custom Context

```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2,
    create_custom_context
)

# Custom analysis with additional context
context = create_custom_context(
    analysis_mode='standard',
    additional_context={
        'focus_area': 'navigation_bar',
        'ignore_ads': True,
        'browser': 'chrome'
    }
)

prompt = prepare_image_prompt_v2(
    test_id='CUSTOM-001',
    scenario='Custom Analysis',
    image_model=image_model,
    dynamic_context=context
)
```

## Direct Service Usage (Advanced)

### Using Jinja2PromptTemplateService

```python
from qm_app.services.prompt_templates import (
    Jinja2PromptTemplateService,
    VisualDiffImageContext,
    VisualDiffDynamicPromptContext
)

# Create contexts
image_ctx = VisualDiffImageContext(
    has_baseline=True,
    has_current=True,
    has_mismatch=False
)

dynamic_ctx = VisualDiffDynamicPromptContext(
    analysis_mode='regression',
    strict_mode=True
)

# Merge contexts
context = {
    'test_name': 'TEST-001',
    'scenario': 'Regression Test',
    'panel_name': 'dashboard',
    **image_ctx.to_dict(),
    **dynamic_ctx.to_dict()
}

# Render template
prompt = Jinja2PromptTemplateService.load_jinja2_template(
    prompt_file='visual_diff_analysis_v2.yaml',
    template_name='visual-diff-unified',
    context=context
)
```

## Available Analysis Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| `standard` | Normal comparison | General visual diff analysis |
| `regression` | Strict comparison | Regression testing, all diffs are failures |
| `feature_change` | Expected changes | Feature updates, ignore described changes |

## Template Caching

### Default Behavior (Cached)
```python
# Templates are cached by default for performance
prompt1 = prepare_image_prompt_v2('TEST-001', 'Login', image_model)
prompt2 = prepare_image_prompt_v2('TEST-002', 'Dashboard', image_model)
# Second call uses cached template
```

### Clear Cache
```python
from qm_app.services.prompt_templates import Jinja2PromptTemplateService

# Clear all caches
Jinja2PromptTemplateService.clear_cache()

# Clear specific file cache
Jinja2PromptTemplateService.clear_cache('visual_diff_analysis_v2.yaml')
```

## Error Handling

```python
from qm_app.services.prompt_templates.exceptions import (
    PromptTemplateError,
    TemplateNotFoundError,
    TemplateRenderError
)

try:
    prompt = prepare_image_prompt_v2(test_id, scenario, image_model)
except TemplateNotFoundError as e:
    print(f"Template not found: {e.template_name}")
except TemplateRenderError as e:
    print(f"Rendering failed: {e.missing_variables}")
except PromptTemplateError as e:
    print(f"General error: {e}")
```

## Migration Guide

### Before (Original Implementation)
```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    load_prompts,
    prepare_image_prompt
)

# Load all prompts
comparison_prompt, mismatch_prompt, comparison_with_mismatch_prompt = load_prompts()

# Prepare prompt (complex logic to choose which template)
prompt = prepare_image_prompt(
    test_id='TEST-001',
    scenario='Login',
    image_model=image_model,
    analysis_mode='comparison',
    comparison_prompt=comparison_prompt,
    mismatch_prompt=mismatch_prompt,
    comparison_with_mismatch_prompt=comparison_with_mismatch_prompt,
    use_mismatch_image=True
)
```

### After (New Jinja2 Implementation)
```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2
)

# Simple single call - template selection is automatic
prompt = prepare_image_prompt_v2(
    test_id='TEST-001',
    scenario='Login',
    image_model=image_model
)
```

## Testing Your Code

### Unit Test Example
```python
import pytest
from unittest.mock import Mock
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2,
    create_regression_context
)

def test_prepare_prompt_regression():
    # Mock ImageModel
    image_model = Mock()
    image_model.screenshot_name = 'test_panel'
    image_model.baseline_image_element = 'data:image/png;base64,abc'
    image_model.current_image_element = 'data:image/png;base64,def'
    image_model.mismatch_image_element = None
    
    # Create context
    context = create_regression_context(strict=True)
    
    # Generate prompt
    prompt = prepare_image_prompt_v2(
        test_id='TEST-001',
        scenario='Regression',
        image_model=image_model,
        dynamic_context=context
    )
    
    # Verify
    assert 'TEST-001' in prompt
    assert 'Regression' in prompt
    assert 'test_panel' in prompt
```

## Common Patterns

### Pattern 1: Standard Visual Diff
```python
prompt = prepare_image_prompt_v2(test_id, scenario, image_model)
```

### Pattern 2: Strict Regression
```python
context = create_regression_context(strict=True)
prompt = prepare_image_prompt_v2(test_id, scenario, image_model, context)
```

### Pattern 3: Feature Validation with Mockups
```python
context = create_feature_change_context(
    change_description=expected_changes_text,
    reference_images=mockup_urls
)
prompt = prepare_image_prompt_v2(test_id, scenario, image_model, context)
```

### Pattern 4: Custom Analysis
```python
context = create_custom_context(
    analysis_mode='standard',
    additional_context={'key': 'value'}
)
prompt = prepare_image_prompt_v2(test_id, scenario, image_model, context)
```

## Best Practices

1. **Use helper functions**: Prefer `prepare_image_prompt_v2()` over direct service calls
2. **Cache awareness**: Don't clear cache unless necessary (e.g., config changes)
3. **Error handling**: Always catch `PromptTemplateError` for robust error handling
4. **Context factories**: Use factory methods (`create_regression_context()`) for common cases
5. **Type hints**: Leverage type hints for IDE autocomplete and type checking
6. **Testing**: Write unit tests for custom contexts and template variations

## Troubleshooting

### Issue: Template not rendering correctly
**Solution**: Check that all required variables are provided in context
```python
from qm_app.services.prompt_templates import Jinja2PromptTemplateService

# Validate context before rendering
try:
    Jinja2PromptTemplateService.validate_context(
        prompt_file='visual_diff_analysis_v2.yaml',
        template_name='visual-diff-unified',
        context=my_context
    )
except TemplateValidationError as e:
    print(f"Missing variables: {e.validation_errors}")
```

### Issue: Cache not updating after template changes
**Solution**: Clear cache after modifying templates
```python
Jinja2PromptTemplateService.clear_cache('visual_diff_analysis_v2.yaml')
```

### Issue: Fallback to old implementation
**Solution**: Check logs for error messages, may indicate YAML syntax errors

## Resources

- **Design Document**: `qm_app/services/prompt_templates/docs/JINJA2_TEMPLATE_ENHANCEMENT_DESIGN.md`
- **Implementation Summary**: `qm_app/services/prompt_templates/docs/IMPLEMENTATION_SUMMARY.md`
- **Tests**: `qm_app/services/prompt_templates/tests/`
- **Template File**: `qm_app/services/prompt_templates/prompt_template_files/visual_diff_analysis_v2.yaml`

## Support

For questions or issues, please refer to:
1. Design document for architecture details
2. Test files for usage examples
3. Docstrings in source code for API documentation
