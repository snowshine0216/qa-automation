# Prompt Templates Components

## PromptTemplateService

**Location**: `prompt_template_service.py`

A simple, focused service for loading LangChain-compatible prompt templates from YAML files.

### Design

The service follows the **Single Responsibility Principle** - it does one thing well: load prompt templates.

### Implementation

```python
class PromptTemplateService:
    @classmethod
    def load_prompt_template(cls, **kwargs) -> Union[None, PromptTemplate]:
        prompt_file = kwargs.get('prompt_file')
        template_name = kwargs.get('template_name')
        
        # Load YAML file
        prompt_file_path = current_dir / 'prompt_template_files' / prompt_file
        yaml_data = load_file(prompt_file_path)
        
        # Find matching template
        for template in yaml_data.get('content', []):
            if template.get('name') == template_name:
                return PromptTemplate.from_template(template.get('content'))
        
        raise Exception(f"Template {template_name} not found")
```

### YAML Structure

Prompt files follow this structure:

```yaml
content:
  - name: "note-analysis"
    content: |
      Analyze the following test failure notes and categorize them.
      
      Notes: {notes}
      
      Return a JSON array with:
      - note_id: The ID of the note
      - category: 1 (Product Defect), 2 (Automation Defect), 3 (Others)
      - reason: Brief explanation
  
  - name: "build-summary"
    content: |
      Summarize the build results for {build_number}.
      
      Statistics: {stats}
```

### Error Handling

The service raises exceptions for:
- Missing YAML file
- Missing 'content' key in YAML
- Template not found in file

## Integration with LangChain

The service returns `PromptTemplate` objects that integrate seamlessly with LangChain:

```python
from langchain_core.output_parsers import JsonOutputParser

prompt = service.load_prompt_template(
    prompt_file='aba_result_analysis.yaml',
    template_name='note-analysis'
)

chain = prompt | llm | JsonOutputParser()
result = await chain.ainvoke({"notes": notes_json})
```

## File Organization

Prompt files are organized by domain:

- `aba_result_analysis.yaml`: ABA test analysis prompts
- `defect_analysis.yaml`: Defect categorization prompts
- `report_generation.yaml`: Report generation prompts
