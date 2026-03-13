# Prompt Templates Service

Template system for LLM prompts with Jinja2 templating and file-based management.

## Overview

Provides:
- Jinja2-based prompt templates
- Template loading and caching
- Variable substitution
- Template management

## Quick Start

```python
from qm_app.services.prompt_templates import PromptTemplateService

templates = PromptTemplateService()

# Get template
template = await templates.get_template('test_analysis')

# Render with variables
prompt = template.render(
    test_name='Login Test',
    failures=5,
    environment='production'
)
```

## Core Components

### Prompt Template Service
**File**: `prompt_template_service.py`

```python
service = PromptTemplateService()

# Get template
template = await service.get_template('template_name')

# List templates
all_templates = await service.list_templates()

# Create template
await service.create_template(
    name='my_template',
    content='Analyze {{data}}'
)
```

### Jinja2 Template Service
**File**: `jinja2_template_service.py`

```python
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2TemplateService

jinja2 = Jinja2TemplateService()

# Render with context
result = await jinja2.render(
    template_text='Hello {{name}}',
    context={'name': 'World'}
)
```

## Running Tests

```bash
pytest qm_app/services/prompt_templates/tests/ -v
```

## Template Examples

### Test Analysis Template

```jinja2
Analyze the following test results:
- Test Name: {{test_name}}
- Status: {{status}}
- Duration: {{duration}}ms
- Error: {{error}}

Provide:
1. Root cause analysis
2. Recommendations
3. Next steps
```

### Code Review Template

```jinja2
Review this code change:

Files Changed: {{files_changed}}
Lines Added: {{additions}}
Lines Removed: {{deletions}}

Code:
{{code}}

Provide feedback on:
1. Code quality
2. Security
3. Performance
```

## Common Operations

```python
service = PromptTemplateService()

# Load template from file
template = await service.load_template_file('templates/analysis.jinja2')

# Render
prompt = template.render(context_dict)

# Cache template
await service.cache_template('my_template', template)
```

## Support

For issues, check test files or open an issue.
