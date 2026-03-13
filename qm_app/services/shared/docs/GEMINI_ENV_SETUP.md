# Gemini / Vertex AI Environment Setup Guide

This guide provides step-by-step instructions for setting up Gemini models via Google Cloud Vertex AI.

## Prerequisites

1. Google Cloud Platform (GCP) account
2. Project with Vertex AI API enabled
3. Service account with appropriate permissions

## Step 1: Create GCP Project (if needed)

1. Go to [GCP Console](https://console.cloud.google.com/)
2. Create a new project or select existing project
3. Note your project ID (e.g., `prj-mstr-dev-management-qv4c`)

## Step 2: Enable Vertex AI API

1. Go to [API Library](https://console.cloud.google.com/apis/library)
2. Search for "Vertex AI API"
3. Click "Enable"
4. Wait for API to be enabled

## Step 3: Create Service Account

1. Navigate to [IAM & Admin → Service Accounts](https://console.cloud.google.com/iam-admin/serviceaccounts)
2. Click "Create Service Account"
3. Fill in details:
   - **Name**: `vertex-ai-apim-sa` (or your preferred name)
   - **Description**: "Service account for Vertex AI API access"
4. Click "Create and Continue"

## Step 4: Grant Permissions

1. In the "Grant this service account access to project" section:
   - Add role: `Vertex AI User`
   - Optionally add: `Vertex AI Service Agent` (for advanced features)
2. Click "Continue"
3. Skip "Grant users access to this service account" section
4. Click "Done"

## Step 5: Create Service Account Key

1. Find your service account in the list
2. Click on the service account email
3. Go to "Keys" tab
4. Click "Add Key" → "Create new key"
5. Select "JSON" format
6. Click "Create"
7. Save the downloaded JSON file securely

## Step 6: Configure Environment Variables

### Option A: File Path (Recommended for Production)

1. Move the service account JSON file to a secure location:
   ```bash
   mkdir -p /etc/secrets/
   mv ~/Downloads/service-account-key.json /etc/secrets/vertex-ai-service-account.json
   chmod 600 /etc/secrets/vertex-ai-service-account.json
   ```

2. Add to `.env`:
   ```bash
   VERTEX_AI_PROJECT_ID=prj-mstr-dev-management-qv4c
   VERTEX_AI_SERVICE_ACCOUNT_JSON=/etc/secrets/vertex-ai-service-account.json
   VERTEX_AI_LOCATION=us-central1
   ```

### Option B: JSON String (For Containerized Deployments)

1. Get the JSON content:
   ```bash
   cat ~/Downloads/service-account-key.json
   ```

2. Add to `.env` (escape quotes properly):
   ```bash
   VERTEX_AI_PROJECT_ID=prj-mstr-dev-management-qv4c
   VERTEX_AI_SERVICE_ACCOUNT_JSON='{"type":"service_account","project_id":"prj-mstr-dev-management-qv4c",...}'
   VERTEX_AI_LOCATION=us-central1
   ```

## Step 7: Add Gemini Configuration

Add to `config/openai_agent_config_v2.yaml`:

```yaml
- name: gemini-2.5-pro
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json: VERTEX_AI_SERVICE_ACCOUNT_JSON
  model: gemini-2.5-pro
  include_usage: true
  temperature: 0.0

- name: gemini-2.0-flash-exp
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json: VERTEX_AI_SERVICE_ACCOUNT_JSON
  model: gemini-2.0-flash-exp
  include_usage: true
  temperature: 0.3
```

## Step 8: Test Configuration

1. Activate virtual environment:
   ```bash
   source .venv/bin/activate
   ```

2. Run test script:
   ```bash
   python -m qm_app.services.shared.tests.debug_playground_model_factory_v2
   ```

3. Check for successful API calls to Gemini models

## Troubleshooting

### Authentication Error
```
Error: Could not automatically determine credentials
```
**Solution:** Ensure `VERTEX_AI_SERVICE_ACCOUNT_JSON` is set correctly

### Project Not Found
```
Error: Project prj-xxx-xxx not found
```
**Solution:** Verify `VERTEX_AI_PROJECT_ID` matches your GCP project ID

### API Not Enabled
```
Error: Vertex AI API has not been used in project
```
**Solution:** Enable Vertex AI API in GCP Console

### Permission Denied
```
Error: Permission 'aiplatform.endpoints.predict' denied
```
**Solution:** Grant service account `Vertex AI User` role

## Security Best Practices

1. **Never commit credentials to version control**
   - Add `.env` and `*.json` to `.gitignore`
   - Use environment variables for secrets

2. **Use file path format for production**
   - Store JSON file in secure location (e.g., `/etc/secrets/`)
   - Set proper file permissions (chmod 600)

3. **Rotate service account keys regularly**
   - Recommended: Every 90 days
   - Create new key before deleting old one

4. **Use least privilege principle**
   - Only grant necessary roles
   - Avoid using project editor/owner roles

5. **Monitor service account usage**
   - Enable GCP Cloud Logging
   - Set up alerts for unusual activity

6. **Use separate service accounts**
   - Dev: `vertex-ai-dev-sa`
   - Staging: `vertex-ai-staging-sa`
   - Production: `vertex-ai-prod-sa`

## Available Gemini Models

| Model Name | Description | Use Case |
|:-----------|:------------|:---------|
| `gemini-2.5-pro` | Most capable model | Complex reasoning, analysis, code generation |
| `gemini-2.0-flash-exp` | Fast experimental model | Quick responses, real-time applications |
| `gemini-1.5-pro` | Previous generation pro | General purpose tasks |
| `gemini-1.5-flash` | Previous generation flash | Fast responses |

## Next Steps

1. Review the [main design document](GEMINI_VERTEX_AI_ENHANCEMENT.md) for full implementation details
2. Add additional Gemini models to your configuration
3. Integrate Gemini models into your agents and workflows

## References

- [Vertex AI Documentation](https://cloud.google.com/vertex-ai/docs)
- [Service Account Best Practices](https://cloud.google.com/iam/docs/best-practices-service-accounts)
- [LiteLLM Vertex AI Provider](https://docs.litellm.ai/docs/providers/vertex)
