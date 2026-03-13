# Langfuse Tracing Integration

This document outlines how to integrate and configure Langfuse for tracking agent processes within the Quality Management application (QAnalyst).

## Overview

We use [Langfuse](https://langfuse.com/) to trace and monitor our LLM agents. This integration utilizes the `openinference-instrumentation-openai-agents` library to automatically capture traces from the OpenAI Agents framework.

## Prerequisites

Ensure the following environment variables are set in your `.env` file (or `settings.py`):

- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_BASE_URL` (often referred to as `LANGFUSE_HOST` in SDKs)

### Django Configuration
In `config.py` and `settings.py`, these values should be mapped to the environment variables.

## Implementation Guide

To enable tracing, you must instrument the application **once** during startup or before your agents proceed to run.

### 1. Instrumentation (Must-Have)

This is the critical step that hooks into the OpenAI Agents framework to capture events.

```python
from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor

# Auto-instruments the OpenAI Agents framework to send traces to Langfuse
OpenAIAgentsInstrumentor().instrument()
```

### 2. Configuration Setup

The instrumentation library and Langfuse client need access to the credentials. In our Django setup, you can ensure they are available in `os.environ` if they aren't automatically picked up, or simply rely on standard Django settings loading if the app is fully initialized.

```python
import os
import django
from django.conf import settings

# If running as a standalone script or tool outside the main server process:
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

# Explicitly set environment variables if needed for the underlying SDKs
# (The SDK usually looks for 'LANGFUSE_HOST', 'LANGFUSE_PUBLIC_KEY', etc. in os.environ)
os.environ["LANGFUSE_PUBLIC_KEY"] = settings.LANGFUSE_PUBLIC_KEY
os.environ["LANGFUSE_SECRET_KEY"] = settings.LANGFUSE_SECRET_KEY
# Note: The SDK often expects 'LANGFUSE_HOST' instead of BASE_URL
os.environ["LANGFUSE_HOST"] = settings.LANGFUSE_BASE_URL 
```

### 3. Verification (Optional)

You can use the following snippet to verify that your application can successfully authenticate with the Langfuse server.

```python
from langfuse import get_client

def verify_langfuse_connection():
    try:
        # Client automatically reads from os.environ (LANGFUSE_PUBLIC_KEY, etc.)
        langfuse = get_client()
        
        if langfuse.auth_check():
            print("✅ Langfuse client is authenticated and ready!")
            return True
        else:
            print("❌ Authentication failed. Please check your credentials and host.")
            return False
    except Exception as e:
        print(f"❌ Error connecting to Langfuse: {e}")
        return False
```

## Usage in Notebooks

When prototyping in Jupyter notebooks (e.g., `qm_app/services/shared/spikes/tracing.ipynb`), remember to:
1. Load the Django settings.
2. Initialize `nest_asyncio` if using async loops.
3. Run the instrumentation setup cell before running any agent code.

```python
import nest_asyncio
nest_asyncio.apply()

from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
OpenAIAgentsInstrumentor().instrument()
```
