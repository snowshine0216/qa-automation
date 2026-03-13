# Prompt Templates Future Enhancements

## Code Quality Issues

### 1. Error Handling

**Current Issues:**
- Generic `Exception` raised instead of specific error types
- No validation of YAML structure
- Missing error context

**Improvements:**
```python
class PromptTemplateError(Exception):
    """Base exception for prompt template errors"""
    pass

class TemplateNotFoundError(PromptTemplateError):
    """Raised when template is not found"""
    pass

class InvalidYAMLError(PromptTemplateError):
    """Raised when YAML structure is invalid"""
    pass

@classmethod
def load_prompt_template(cls, **kwargs) -> PromptTemplate:
    prompt_file = kwargs.get('prompt_file')
    template_name = kwargs.get('template_name')
    
    if not prompt_file or not template_name:
        raise ValueError("Both prompt_file and template_name are required")
    
    try:
        yaml_data = load_file(prompt_file_path)
    except FileNotFoundError:
        raise PromptTemplateError(f"Prompt file not found: {prompt_file}")
    
    if not yaml_data or 'content' not in yaml_data:
        raise InvalidYAMLError(f"Invalid YAML structure in {prompt_file}")
    
    # ... rest of implementation
```

### 2. Type Hints

Add complete type annotations:

```python
from typing import Optional, Dict, Any
from langchain_core.prompts import PromptTemplate

class PromptTemplateService:
    @classmethod
    def load_prompt_template(
        cls,
        prompt_file: str,
        template_name: str
    ) -> PromptTemplate:
        ...
```

### 3. Validation

Add YAML schema validation:

```python
from pydantic import BaseModel, validator
from typing import List

class PromptContent(BaseModel):
    name: str
    content: str
    
    @validator('content')
    def content_not_empty(cls, v):
        if not v.strip():
            raise ValueError('Content cannot be empty')
        return v

class PromptFile(BaseModel):
    content: List[PromptContent]
```

## Feature Enhancements

### 1. Template Versioning

Support multiple versions of the same template:

```yaml
content:
  - name: "note-analysis"
    version: "1.0"
    content: |
      Old prompt format...
  
  - name: "note-analysis"
    version: "2.0"
    content: |
      New improved prompt format...
```

```python
def load_prompt_template(
    cls,
    prompt_file: str,
    template_name: str,
    version: str = "latest"
) -> PromptTemplate:
    ...
```

### 2. Template Inheritance

Allow templates to extend base templates:

```yaml
content:
  - name: "base-analysis"
    content: |
      Analyze the following: {data}
      
      {additional_instructions}
  
  - name: "detailed-analysis"
    extends: "base-analysis"
    content: |
      additional_instructions: |
        Provide detailed breakdown including:
        1. Summary
        2. Key findings
        3. Recommendations
```

### 3. Template Variables Validation

Validate required variables at load time:

```yaml
content:
  - name: "note-analysis"
    required_vars: ["notes", "categories"]
    optional_vars: ["context"]
    content: |
      Analyze {notes} into {categories}.
      Context: {context}
```

### 4. Caching

Cache loaded templates to avoid repeated file I/O:

```python
from functools import lru_cache

class PromptTemplateService:
    _cache: Dict[str, PromptTemplate] = {}
    
    @classmethod
    def load_prompt_template(
        cls,
        prompt_file: str,
        template_name: str,
        use_cache: bool = True
    ) -> PromptTemplate:
        cache_key = f"{prompt_file}::{template_name}"
        
        if use_cache and cache_key in cls._cache:
            return cls._cache[cache_key]
        
        prompt = cls._load_from_file(prompt_file, template_name)
        
        if use_cache:
            cls._cache[cache_key] = prompt
        
        return prompt
```

### 5. Hot Reloading

Support reloading templates without restarting the application:

```python
import watchdog
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class PromptFileWatcher(FileSystemEventHandler):
    def on_modified(self, event):
        if event.src_path.endswith('.yaml'):
            # Clear cache for modified file
            PromptTemplateService.clear_cache(event.src_path)
```

### 6. Template Testing Framework

Built-in testing utilities:

```python
class PromptTemplateService:
    @classmethod
    def test_template(
        cls,
        prompt_file: str,
        template_name: str,
        test_inputs: Dict[str, Any],
        expected_output_schema: Optional[Dict] = None
    ) -> bool:
        """Test a template with sample inputs"""
        prompt = cls.load_prompt_template(prompt_file, template_name)
        
        # Validate all required variables are in test_inputs
        missing_vars = set(prompt.input_variables) - set(test_inputs.keys())
        if missing_vars:
            raise ValueError(f"Missing test inputs: {missing_vars}")
        
        # Format the prompt
        formatted = prompt.format(**test_inputs)
        
        # Validate output schema if provided
        if expected_output_schema:
            # Use JSON schema validation
            pass
        
        return True
```

## Django Conventions

### 1. Settings Integration

Move configuration to Django settings:

```python
# settings.py
PROMPT_TEMPLATES = {
    'BASE_DIR': BASE_DIR / 'qm_app' / 'services' / 'prompt_templates' / 'prompt_template_files',
    'CACHE_ENABLED': True,
    'CACHE_TTL': 3600,
    'VALIDATION_ENABLED': True,
}

# prompt_template_service.py
from django.conf import settings

class PromptTemplateService:
    BASE_DIR = settings.PROMPT_TEMPLATES['BASE_DIR']
    CACHE_ENABLED = settings.PROMPT_TEMPLATES['CACHE_ENABLED']
```

### 2. Management Commands

Add Django management commands:

```python
# management/commands/validate_prompts.py
from django.core.management.base import BaseCommand

class Command(BaseCommand):
    help = 'Validate all prompt templates'
    
    def handle(self, *args, **options):
        service = PromptTemplateService()
        service.validate_all_templates()
```

### 3. Admin Integration

Add admin interface for managing prompts:

```python
from django.contrib import admin
from .models import PromptTemplate

@admin.register(PromptTemplate)
class PromptTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'file', 'version', 'last_modified']
    search_fields = ['name', 'content']
```

## Documentation

### 1. Inline Documentation

Add comprehensive docstrings:

```python
def load_prompt_template(
    cls,
    prompt_file: str,
    template_name: str
) -> PromptTemplate:
    """
    Load a LangChain PromptTemplate from a YAML file.
    
    Args:
        prompt_file: Name of the YAML file (e.g., 'aba_result_analysis.yaml')
        template_name: Name of the template within the file
    
    Returns:
        PromptTemplate: LangChain PromptTemplate object
    
    Raises:
        TemplateNotFoundError: If template doesn't exist
        InvalidYAMLError: If YAML structure is invalid
        FileNotFoundError: If prompt file doesn't exist
    
    Example:
        >>> service = PromptTemplateService()
        >>> prompt = service.load_prompt_template(
        ...     'aba_result_analysis.yaml',
        ...     'note-analysis'
        ... )
        >>> result = prompt.format(notes="Test failure")
    """
```

### 2. Prompt Documentation

Document each prompt's purpose and variables:

```yaml
content:
  - name: "note-analysis"
    description: "Categorizes test failure notes using LLM"
    author: "QA Team"
    version: "2.0"
    last_updated: "2024-01-15"
    variables:
      notes: "JSON array of note objects"
    output_format: "JSON array with category and reason"
    content: |
      ...
```

## Testing

### 1. Unit Tests

```python
def test_load_nonexistent_template():
    with pytest.raises(TemplateNotFoundError):
        PromptTemplateService.load_prompt_template(
            'nonexistent.yaml',
            'test'
        )

def test_template_variables():
    prompt = PromptTemplateService.load_prompt_template(
        'aba_result_analysis.yaml',
        'note-analysis'
    )
    assert 'notes' in prompt.input_variables
```

### 2. Integration Tests

Test with actual LLM:

```python
@pytest.mark.integration
async def test_prompt_with_llm():
    prompt = PromptTemplateService.load_prompt_template(
        'aba_result_analysis.yaml',
        'note-analysis'
    )
    
    llm = LLMService().get_llm()
    result = await (prompt | llm).ainvoke({"notes": "..."})
    
    assert result is not None
```
