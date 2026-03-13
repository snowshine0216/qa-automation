# Visual Diff Analyzer Configuration Guide

## Configuration Strategy

This project uses a **hybrid configuration strategy**, dividing configuration into two parts:

| Configuration Type | Storage Location | Version Control | Examples |
|---------|---------|---------|------|
| **Sensitive Information** | `.env` | ❌ Not committed to Git | API keys, passwords, tokens |
| **Business Configuration** | `config/analyzer_config.yaml` | ✅ Committed to Git | Model parameters, thresholds, category definitions |
| **Environment Differences** | `.env` | ❌ Not committed to Git | Database address, Redis URL |

## Advantages

- ✅ **Reuse existing configuration**: Azure OpenAI, Redis, database and other configurations directly reuse the existing `.env` configuration
- ✅ **Security**: Sensitive information is not leaked to Git repository
- ✅ **Maintainability**: Business configuration can be version controlled and shared with team
- ✅ **Avoid duplication**: No need to repeatedly configure the same services

## Configuration Files

### 1. `.env` file (Not committed to Git)

Add the following content to the existing `.env` file:

```bash
# ========================================
# Visual Diff Analyzer Configuration
# ========================================

# OpenRouter AI Configuration (Free Vision Model)
# 1. Visit https://openrouter.ai/ to register an account
# 2. Generate API key (free)
# 3. Fill in below
OPENROUTER_API_KEY=your_openrouter_api_key_here

# Site information (for OpenRouter ranking, optional)
VISUAL_DIFF_SITE_URL=http://tec-l-1081462.labs.microstrategy.com:8080
VISUAL_DIFF_SITE_NAME=QAnalyst Visual Diff Analyzer

# Storage path configuration
VISUAL_DIFF_BASE_PATH=/data/visual_diff_analyzer

# ========================================
# Note: The following configurations reuse existing environment variables
# ========================================
# - Azure OpenAI: AZURE_4O_OPENAI_KEY, AZURE_4O_BASE_URL, AZURE_4O_MODEL, AZURE_4O_API_VERSION
# - Redis: REDIS_URL
# - Database: DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT
```

### 2. `config/analyzer_config.yaml` (Committed to Git)

Business logic configuration, created in `config/analyzer_config.yaml`, includes:
- AI model parameters (temperature, max_tokens, etc.)
- Web scraper configuration (timeout, retry count, etc.)
- Screenshot configuration (quality, size, etc.)
- Classification configuration (10 supported difference categories)
- Report configuration
- Cache configuration

## Usage

### 1. Basic Usage

```python
from qm_app.services.visual_diff.config import get_config

# Get configuration instance
config = get_config()

# Get OpenRouter configuration (includes API key)
openrouter_cfg = config.get_openrouter_config()
print(openrouter_cfg['model'])  # nvidia/nemotron-nano-12b-v2-vl:free
print(openrouter_cfg['api_key'])  # Read from .env

# Get Azure OpenAI configuration
azure_cfg = config.get_azure_openai_config()
print(azure_cfg['endpoint'])  # Read from .env
print(azure_cfg['model'])  # gpt-4o

# Get other configurations
scraper_cfg = config.get_scraper_config()
screenshot_cfg = config.get_screenshot_config()
```

### 2. Convenience Functions

```python
from qm_app.services.visual_diff.config import (
    get_openrouter_config,
    get_azure_openai_config,
    get_supported_categories,
)

# Directly get configurations
openrouter = get_openrouter_config()
azure = get_azure_openai_config()
categories = get_supported_categories()
```

### 3. Usage in Services

```python
from qm_app.services.visual_diff.config import get_config

class ImageProcessor:
    def __init__(self):
        config = get_config()
        self.openrouter_cfg = config.get_openrouter_config()
        self.azure_cfg = config.get_azure_openai_config()
        
        # Initialize AI client
        self.openrouter_client = OpenAI(
            api_key=self.openrouter_cfg['api_key'],
            base_url=self.openrouter_cfg['base_url'],
        )
```

## Configuration Items

### OpenRouter Configuration
- `model`: Model to use (default: nvidia/nemotron-nano-12b-v2-vl:free)
- `max_tokens`: Maximum output tokens (default: 2048)
- `temperature`: Temperature parameter (default: 0.3, more deterministic)
- `max_concurrent_requests`: Number of concurrent requests (default: 5)

### Azure OpenAI Configuration
- `max_tokens`: Maximum output tokens (default: 3000)
- `temperature`: Temperature parameter (default: 0.3)

### Screenshot Configuration
- `quality`: Image quality 1-100 (default: 90)
- `max_size`: Maximum size per screenshot (default: 5MB)
- `viewport_width/height`: Browser viewport size (default: 1920x1080)

### Classification Configuration
10 supported difference categories:
1. `TEXT_CHANGE` - Text content change
2. `NUMBER_FORMAT` - Number format difference
3. `DATE_FORMAT` - Date format difference
4. `COLOR_DEVIATION` - Color deviation
5. `LAYOUT_SHIFT` - Layout shift
6. `CHART_VALUE_ANOMALY` - Chart value anomaly
7. `INTERACTIVE_CONTROL_STATE` - Interactive control state
8. `MISSING_ELEMENT` - Missing element
9. `EXTRA_ELEMENT` - Extra element
10. `RENDERING_ISSUE` - Rendering issue

## How to Get OpenRouter API Key

1. Visit https://openrouter.ai/
2. Register an account (supports Google login)
3. Go to Settings → API Keys
4. Click "Create Key" to create API key
5. Copy the key and fill in `OPENROUTER_API_KEY` in `.env`

**Note**: Nemotron Nano 12B 2 VL is a completely free model, no top-up required.

## Configuration Validation

Run the following command to verify the configuration is correct:

```bash
python qm_app/services/visual_diff/config_example.py
```

If the configuration is correct, it will output all configuration items (sensitive information redacted).

## Common Issues

### Q1: Missing Environment Variable Error

**Error Message**:
```
ValueError: Missing required environment variables:
  - OpenRouter API Key (OPENROUTER_API_KEY)
```

**Solution**: Check if the corresponding environment variable is correctly configured in the `.env` file.

### Q2: Configuration File Not Found

**Error Message**:
```
FileNotFoundError: Configuration file not found: /path/to/analyzer_config.yaml
```

**Solution**: Ensure the `config/analyzer_config.yaml` file exists.

### Q3: Redis Connection Failed

**Error Message**:
```
redis.exceptions.ConnectionError: Error connecting to Redis
```

**Solution**: Check if the `REDIS_URL` configuration in `.env` is correct and if the Redis service is running.

## File Structure

```
qanalyst/
├── .env                           # Sensitive configuration (not committed to Git)
├── .env.visual_diff_template      # Configuration template
├── config/
│   └── analyzer_config.yaml       # Business configuration (committed to Git)
└── qm_app/
    └── services/
        └── visual_diff/
            ├── config.py          # Configuration management module
            ├── config_example.py  # Usage examples
            └── README_CONFIG.md   # This file
```

## Configuration Update Process

1. **Modify business logic configuration** (model parameters, thresholds, etc.)
   - Edit `config/analyzer_config.yaml`
   - Commit to Git to share with team

2. **Modify sensitive configuration** (API keys, etc.)
   - Edit `.env` file
   - **Do not** commit to Git

3. **Add new configuration items**
   - Add configuration to `analyzer_config.yaml`
   - Add corresponding getter method in the `VisualDiffConfig` class in `config.py`
   - Update this README document
