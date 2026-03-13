# Artifact Tools Documentation

## Overview
This module provides standardized tools and services for managing artifacts (documents) within the QA Analyst workflow. It enables agents to save generated content (like QA Plans, Designs, Reviews) and retrieve them later for further processing or evaluation.

The system supports strict typing for critical documents (`DocumentType`) while allowing some flexibility in file naming via vague matching during retrieval.

## User-Facing Usage Cases

### 1. Saving Generated Artifacts
**When:** After an agent (e.g., Draft Agent, Architect Agent) has generated a complete document.
**What:** Persists the content to storage (currently local filesystem) associated with the `session_id`.
**Tools:** `save_artifact`
**Example Scenarios:**
- Saving a newly created "QA Test Plan".
- Saving a "Refined QA Plan" after evaluation.
- Storing "Context" gathered from external sources.

### 2. Loading Artifacts for Context/Evaluation
**When:** An agent needs to read a previously generated document to perform its task.
**What:** Retrieves content based on the session and document type.
**Tools:** `load_artifact`
**Example Scenarios:**
- Evaluation Agent loading a "QA Plan" to critique it.
- Refinement Agent loading the "Evaluation Report" to improve the plan.
- A user querying the status of a specific document.

## How to Run

### Installation & Setup
The artifact tools are initialized with an `ArtifactStorageService` (usually `LocalFileStorageService`) and a `session_id`.

```python
from qm_app.services.qa_service.qa_plan_service.storage import LocalFileStorageService
from qm_app.services.shared.tools.artifact_tools import (
    create_save_artifact_tool,
    create_load_artifact_tool
)

# 1. Initialize Storage
storage_service = LocalFileStorageService()

# 2. Define Session
session_id = "test-session-123"

# 3. Create Tools for Agent
save_tool = create_save_artifact_tool(storage_service, session_id)
load_tool = create_load_artifact_tool(storage_service, session_id)

# 4. Pass to Agent
# agent = Agent(..., tools=[save_tool, load_tool])
```

### Usage Examples

#### 1. Service-Level Usage (Python)
Directly using the service in your application code (non-agent context).

**Saving an Artifact:**
```python
# Save a QA Plan with specific metadata
await storage_service.save_artifact(
    session_id=session_id,
    stage="draft",
    document_type="qa_plan",
    content="# Detailed QA Plan\n...",
    metadata={"filename": "qa_plan.md"},
)
```

**Loading an Artifact (Exact & Vague Match):**
```python
# Exact match (looks for file including qa_plan)
content = await storage_service.load_artifact(
    session_id=session_id,
    document_type="qa_plan",
)

# Vague match
# If 'qa_plan.md' does not exist, the service will search for 
# any file containing 'qa_plan' in the name (e.g., 'draft_qa_plan_v1.md').
# This allows for flexible file naming while maintaining structured access.
```

#### 2. Agent Tool Usage
How the LLM interacts with the tools via the defined models in `qm_app/services/shared/models/artifact.py`.

**Case A: Saving a Document**
*   **Tool:** `save_artifact`
*   **Model:** `SaveArtifactInput`
*   **Prompt:** "Save the QA plan you just generated."
*   **Tool Call:**
    ```json
    {
      "filename": "qa_plan.md",
      "content": "# QA Plan Content...",
      "document_type": "qa_plan"
    }
    ```

**Case B: Loading a Document**
*   **Tool:** `load_artifact`
*   **Model:** `LoadArtifactInput`
*   **Prompt:** "Read the QA plan I created earlier."
*   **Tool Call:**
    ```json
    {
      "document_type": "qa_plan"
    }
    ```
    *Note: The system will prefer an exact match for `qa_plan` but will fallback to vague matching if necessary.*

## Available Models & Tools Mapping

See `qm_app/services/shared/models/artifact.py` for detailed field definitions.

| Operation | Tool Name | Input Model | Output Model | Supported Types (`DocumentType`) |
| :--- | :--- | :--- | :--- | :--- |
| **Save** | `save_artifact` | `SaveArtifactInput` | `SaveArtifactOutput` | `qa_plan`, `background`, `design`, `review`, `qa_context`, `dev_context`, `data`, `evaluation`, `refined_plan` |
| **Load** | `load_artifact` | `LoadArtifactInput` | `LoadArtifactOutput` | Same as above. Supports vague matching on filename. |
