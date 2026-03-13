# Prompt Templates Service Documentation

## Overview

The Prompt Templates Service manages LLM prompt templates stored as YAML files, providing a centralized way to load and manage prompts for various AI-powered features in the Quality Tool Suite.

## Key Features

- **YAML-Based Storage**: Prompts stored in structured YAML format
- **Template Management**: Easy loading and retrieval of prompt templates
- **LangChain Integration**: Seamless integration with LangChain's `PromptTemplate`
- **Version Control**: Prompt templates are version-controlled alongside code

## Directory Structure

- `prompt_template_service.py`: Core service for loading templates
- `prompt_template_files/`: Directory containing YAML prompt files
  - `aba_result_analysis.yaml`: Prompts for ABA test analysis
  - Other domain-specific prompt files

## Quick Start

```python
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

service = PromptTemplateService()
prompt = service.load_prompt_template(
    prompt_file='aba_result_analysis.yaml',
    template_name='note-analysis'
)
```

Refer to the following documents for more details:

- [Components](components.md)
- [API Usage](api_usage.md)
- [Future Enhancements](future_enhancements.md)
