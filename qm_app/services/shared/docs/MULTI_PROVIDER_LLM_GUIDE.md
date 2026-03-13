# LiteLLM Multi-Provider Integration Guide

This guide explains how to use the unified multi-provider LLM system supporting OpenRouter, Azure OpenAI, Vertex AI/Gemini, and direct OpenAI.

## Quick Start

### Basic Usage

```python
from qm_app.services.shared.simple_model_factory import SimpleModelFactory

# Load any model by name
bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/claude-sonnet-4.5")
bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")
```

### Using with OpenAI Agent SDK

```python
from agents import Agent, ModelSettings

# Create model bundle
bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")

# Use in an agent
agent = Agent(
    name="MyAgent",
    instructions="You are a helpful AI assistant.",
    model=bundle.model,
    model_settings=ModelSettings(temperature=bundle.temperature),
)

result = agent.run("What is machine learning?")
print(result.output)
```

## Configuration

### 1. Environment Variables

Add to `.env`:

```bash
# Vertex AI / Gemini Configuration
VERTEX_AI_PROJECT_ID=your-gcp-project-id
VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH=/app/config/gcp-service-account.json
VERTEX_AI_LOCATION=us-central1
```

### 2. GCP Service Account Setup

1. **Create Service Account** in [GCP Console](https://console.cloud.google.com/iam-admin/serviceaccounts)
   - Name: `vertex-ai-apim-sa`
   - Role: `Vertex AI User`

2. **Create and Download Key**
   - Go to service account → Keys → Add Key → Create new key
   - Choose JSON format
   - Save as `config/gcp-service-account.json`

3. **Enable Vertex AI API**
   - Go to [API Library](https://console.cloud.google.com/apis/library)
   - Search "Vertex AI API" and click Enable

4. **Security**
   - File is already in `.gitignore` - **never commit it**
   - Set permissions: `chmod 644 config/gcp-service-account.json`

### 3. Docker Configuration

The service account JSON is mounted as a read-only volume in `docker-compose.yml`:

```yaml
volumes:
  - ./config/gcp-service-account.json:/app/config/gcp-service-account.json:ro
```

## Available Models

### Listing Configured Models

```python
names = SimpleModelFactory.list_model_names()
print(names)
# Output: ['azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro', ...]
```

### Model Configurations

See `config/openai_agent_config_v2.yaml` for all available models. Each model is identified by a unique  `name` field:

- **OpenRouter**: `openrouter/claude-sonnet-4.5`, `openrouter/llama-3.3-70b-instruct`
- **Azure OpenAI**: `azure/4o`, `azure/4.1`, `azure/5.1`
- **Vertex AI**: `vertex_ai/gemini-2.5-pro`, `vertex_ai/gemini-2.0-flash-exp`
- **Direct OpenAI**: `openai/gpt-4o-mini`

## Testing

### Unit Tests

```bash
source .venv/bin/activate
pytest qm_app/services/shared/tests/test_model_factory_v2.py -v
```

### Debug Playground (Real API Calls)

```bash
source .venv/bin/activate
python -m qm_app.services.shared.tests.debug_playground_model_factory_v2
```

**Note**: The playground makes real API calls that may incur costs.

## Common Operations

### Switching Between Providers

```python
# Use Azure for production
azure_bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

# Use Gemini for experimentation
gemini_bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")

# Use OpenRouter for variety
openrouter_bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/claude-sonnet-4.5")
```

### Adding New Models

1. **Update Configuration** (`config/openai_agent_config_v2.yaml`):

```yaml
- name: vertex_ai/gemini-pro-custom
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json_path: VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH
  model: gemini-1.5-pro
  include_usage: true
  temperature: 0.0
```

2. **Use Immediately**:

```python
bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-pro-custom")
```

## Troubleshooting

### Vertex AI Authentication Error

```
Error: Could not automatically determine credentials
```

**Solution**: 
- Ensure `VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH` is set correctly in `.env`
- Verify the JSON file is mounted in `docker-compose.yml`
- Check file permissions: `chmod 644 config/gcp-service-account.json`

### Project Not Found

```
Error: Project prj-xxx-xxx not found
```

**Solution**: 
- Verify `VERTEX_AI_PROJECT_ID` matches your GCP project ID
- Check project ID in [GCP Console](https://console.cloud.google.com)

### API Not Enabled

```
Error: Vertex AI API has not been used in project
```

**Solution**:
- Enable Vertex AI API in [API Library](https://console.cloud.google.com/apis/library)

### Permission Denied

```
Error: Permission 'aiplatform.endpoints.predict' denied
```

**Solution**:
- Grant service account `Vertex AI User` role in GCP Console

### Debug Mode

Enable detailed logging:

```python
import os
os.environ["LITELLM_LOG"] = "DEBUG"

bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")
```

## Performance

- **Profile Caching**: Configurations are cached after first load (< 1ms for subsequent calls)
- **Gemini Pro**: Higher latency, better quality (complex reasoning)
- **Gemini Flash**: Lower latency, good quality (real-time apps)
- **Region**: Default `us-central1` for lowest latency

## Security Best Practices

1. ✅ Service account JSON is in `.gitignore` (already configured)
2. ✅ Mount as read-only in Docker (`:ro` flag)
3. ⚠️ Rotate service account keys every 90 days
4. ⚠️ Use separate service accounts for dev/staging/production
5. ⚠️ Monitor usage in GCP Cloud Logging

## References

- [Design Document](qm_app/services/shared/docs/GEMINI_VERTEX_AI_ENHANCEMENT.md)
- [LiteLLM Vertex AI Docs](https://docs.litellm.ai/docs/providers/vertex)
- [Vertex AI Documentation] (https://cloud.google.com/vertex-ai/docs)
- [Gemini Models](https://ai.google.dev/gemini-api/docs/models)

## Support

For issues or questions:
1. Check this guide and the design document
2. Review debug playground output for diagnostics
3. Check application logs for detailed error messages
4. Verify GCP credentials and API quotas in GCP Console
