# Prompt Templates API Usage

## Loading a Prompt Template

### Basic Usage

```python
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

service = PromptTemplateService()

# Load a specific template
prompt = service.load_prompt_template(
    prompt_file='aba_result_analysis.yaml',
    template_name='note-analysis'
)

# Use with LangChain
from langchain_core.output_parsers import JsonOutputParser
from qm_app.services.llm.llm_service import LLMService

llm = LLMService().get_llm()
chain = prompt | llm | JsonOutputParser()

result = await chain.ainvoke({
    "notes": json.dumps(notes_data)
})
```

## Creating New Prompt Templates

### 1. Create YAML File

Create a new file in `prompt_template_files/`:

```yaml
# my_prompts.yaml
content:
  - name: "my-analysis"
    content: |
      Analyze the following data: {data}
      
      Provide insights on:
      1. Key patterns
      2. Anomalies
      3. Recommendations
      
      Format your response as JSON.
  
  - name: "my-summary"
    content: |
      Summarize: {text}
      
      Keep it under 100 words.
```

### 2. Load and Use

```python
prompt = service.load_prompt_template(
    prompt_file='my_prompts.yaml',
    template_name='my-analysis'
)
```

## Best Practices

### 1. Template Variables

Use clear, descriptive variable names:

```yaml
# Good
content: |
  Analyze test results for build {build_number}.
  Failed tests: {failed_tests}
  
# Avoid
content: |
  Analyze {x} for {y}.
```

### 2. Structured Output

Request structured output for easier parsing:

```yaml
content: |
  Return JSON with this structure:
  {{
    "summary": "...",
    "details": [...],
    "confidence": 0.95
  }}
```

### 3. Few-Shot Examples

Include examples in prompts for better results:

```yaml
content: |
  Categorize the test failure.
  
  Examples:
  - "NullPointerException in login" -> Product Defect
  - "Selenium timeout waiting for element" -> Automation Defect
  
  Now categorize: {failure_description}
```

## Error Handling

```python
try:
    prompt = service.load_prompt_template(
        prompt_file='aba_result_analysis.yaml',
        template_name='note-analysis'
    )
except Exception as e:
    logger.error(f"Failed to load prompt: {e}")
    # Fallback to default prompt
    prompt = PromptTemplate.from_template("Analyze: {data}")
```

## Testing Prompts

### Unit Test Example

```python
def test_prompt_loading():
    service = PromptTemplateService()
    prompt = service.load_prompt_template(
        prompt_file='aba_result_analysis.yaml',
        template_name='note-analysis'
    )
    
    assert prompt is not None
    assert 'notes' in prompt.input_variables
```

### Integration Test

```python
async def test_prompt_with_llm():
    service = PromptTemplateService()
    prompt = service.load_prompt_template(
        prompt_file='aba_result_analysis.yaml',
        template_name='note-analysis'
    )
    
    llm = LLMService().get_llm()
    chain = prompt | llm | JsonOutputParser()
    
    result = await chain.ainvoke({
        "notes": '[{"note_id": "1", "note_title": "Test"}]'
    })
    
    assert isinstance(result, list)
    assert 'category' in result[0]
```
