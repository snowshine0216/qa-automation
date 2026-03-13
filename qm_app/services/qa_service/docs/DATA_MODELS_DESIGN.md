# Data Models Design

## Overview
This document defines the data models used in the QA Plan Service. All models are defined using Python `dataclasses` or `pydantic` models to ensure type safety and structured data exchange.

## QAPlanRequest

```python
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime

@dataclass
class QAPlanRequest:
    """Request model for QA plan generation."""
    
    # Primary Input
    request_text: str                      # Natural language request (may contain links)
    
    # Page identifiers
    qa_plan_page_id: Optional[str] = None  # Existing page to update
    parent_page_id: Optional[str] = None   # Parent if creating new page
    space_key: str = "QA"                  # Confluence space
    
    # Inputs (extracted from text or provided explicitly)
    confluence_urls: List[str] = field(default_factory=list)      # Reference pages (Rich media analyzed)
    jira_issues: List[str] = field(default_factory=list)          # Keys or links
    github_prs: List[str] = field(default_factory=list)           # Links or branches
    background_files: List[str] = field(default_factory=list)     # Paths to background docs
    
    # Metadata
    feature_title: Optional[str] = None
    requested_by: Optional[str] = None
    priority: str = "Medium"
```

## QAPlanResult

```python
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime

@dataclass
class QAPlanResult:
    """Result model for QA plan generation execution."""
    
    success: bool
    message: str
    
    # Execution Details
    page_id: Optional[str] = None
    page_url: Optional[str] = None
    page_version: Optional[int] = None
    operation_type: Optional[str] = None  # "create" or "update"
    
    # Metrics
    execution_time_seconds: float = 0.0
    agent_iterations: int = 0
    subagents_used: List[str] = field(default_factory=list)
    
    # Content Metrics
    test_scenarios_count: int = 0
    risks_identified: int = 0
    
    # Errors and Warnings
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    # Metadata
    completed_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "message": self.message,
            "page_id": self.page_id,
            "page_url": self.page_url,
            "page_version": self.page_version,
            "operation_type": self.operation_type,
            "execution_time_seconds": self.execution_time_seconds,
            "agent_iterations": self.agent_iterations,
            "subagents_used": self.subagents_used,
            "test_scenarios_count": self.test_scenarios_count,
            "risks_identified": self.risks_identified,
            "errors": self.errors,
            "warnings": self.warnings,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }
```

## File System Context (Agent State)

Instead of a monolithic state object, the DeepAgent uses the file system to manage state and context.

**Directory Structure**:
- `/inputs.json`: The initial request data.
- `/todos.md`: The current plan and task list (managed by `write_todos`).
- `/docs/`: Directory for gathered documentation.
    - `page_{id}.md`: Content of a Confluence page.
    - `issue_{key}.json`: Data of a Jira issue.
- `/workspace/`: Directory for working drafts.
    - `analysis.md`: Intermediate analysis and requirements.
    - `qa_plan_draft.md`: The drafted QA plan content.
- `/logs/`: Execution logs.

This approach allows subagents to independently read and write to the shared context without complex state passing.
