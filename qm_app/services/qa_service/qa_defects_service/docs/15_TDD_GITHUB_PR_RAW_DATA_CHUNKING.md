# QA Defects Service - GitHub PR Raw Data with LLM Chunking

## Document Metadata

- **Status**: Approved with Suggestions (Post-Review Update)
- **Created**: 2026-01-24
- **Last Updated**: 2026-01-24
- **Author**: TDD Architect
- **Review Status**: Post-review enhancements applied
- **Related Documents**:
  - `2_DESIGN_TOOLS.md` (Tool design patterns)
  - `2_1_DESIGN_TOOLS_REFACTOR_UNIFIED_CONTEXT.md` (Unified context design)
  - `qm_app/services/llm/llm_service.py` (Token counting)
  - `qm_app/services/text_transformation/chunk_manager.py` (Chunking patterns)
  - `qm_app/services/github_service/models/models.py` (GitHub data models)
  - `15_REVIEW_RESULTS.md` (Review feedback - applied)

---

## 1. Executive Summary

### Problem Statement

Currently, `GitHubPRItem` transforms raw GitHub PR data into LLM-friendly summaries (via `changed_files_details` and `commits_summary`). However, this transformation loses the original raw data that may be valuable for:

1. **Downstream LLM Analysis**: LLM agents may need access to full patch content, commit metadata, or file details for deeper analysis
2. **Debugging & Auditing**: Raw data helps verify transformation correctness
3. **Flexible Processing**: Different analysis tasks may require different views of the same data

Additionally, when raw PR data exceeds LLM token limits, it should be intelligently chunked to enable progressive or selective processing.

### Proposed Solution

Enhance `GitHubPRItem` with:

1. **Enhanced `GitHubPRData`** - Add `to_text()` and `to_summary_text()` methods to existing model (NO separate `GitHubPRRawData` class)
2. **`raw_data_token_count: int`** - Cached token count for the raw data
3. **`raw_data_chunks: List[str]`** - Pre-computed chunks when data exceeds token limits
4. **Chunking Service** - A utility to chunk PR data based on configurable token limits with **oversized line handling**

### Key Design Decision: Reuse `GitHubPRData` (No Duplication)

> **IMPORTANT**: Per review feedback, we do NOT create a separate `GitHubPRRawData` model. Instead, we enhance the existing `GitHubPRData` and `FileChangeData` models with `to_text()` methods. This avoids:
> - Memory duplication (raw data stored twice)
> - Model confusion (two similar models)
> - Unnecessary data transformation overhead

### Benefits

| Aspect | Before | After |
|--------|--------|-------|
| **Data Preservation** | Raw data discarded | Raw data accessed via `GitHubPRData.to_text()` |
| **LLM Flexibility** | Fixed summaries only | Summaries + full text access |
| **Large PR Handling** | May exceed context limits | Automatic chunking with oversized line handling |
| **Token Awareness** | No token counting | Pre-computed token counts |
| **Downstream Control** | None | LLM can select chunks as needed |
| **Memory Efficiency** | N/A | Single data model (no duplication) |

---

## 2. Architecture Overview

### 2.1 Data Flow Diagram

```mermaid
graph TD
    A[GitHubPRService.fetch_multiple_prs_async] -->|GitHubPRData| B[_create_successful_pr_item]
    B -->|Transform| C[GitHubPRItem with summaries]
    B -->|NEW: to_text| D[GitHubPRData.to_text]
    D -->|Token Count| E[LLMService.count_tokens]
    E -->|If exceeds limit| F[PRDataChunker.chunk]
    F -->|Chunks with oversized line handling| G[GitHubPRItem.raw_data_chunks]
    B -->|Store reference| H[GitHubPRItem.pr_data]
    E -->|Store| I[GitHubPRItem.raw_data_token_count]

    subgraph "Downstream LLM Consumption"
        J[DefectAnalyzerAgent] -->|Check| K{raw_data_token_count < limit?}
        K -->|Yes| L[Use pr_data.to_text directly]
        K -->|No| M[Iterate raw_data_chunks]
        M -->|Per chunk| N[LLM Analysis]
        N -->|Aggregate| O[Combined Result]
    end
```

### 2.2 Component Responsibilities

| Component | Responsibility |
|-----------|---------------|
| **`GitHubPRData` (enhanced)** | Existing model with new `to_text()` and `to_summary_text()` methods |
| **`FileChangeData` (enhanced)** | Existing model with new `to_text()` method for raw output |
| **`CommitActivityData` (enhanced)** | Existing model with new `to_text()` method for raw output |
| **`GitHubPRItem`** | Enhanced with pr_data reference, token_count, and chunks fields |
| **`PRDataChunker`** | Utility to chunk large PR data with **oversized line handling** |
| **`LLMService`** | Token counting via `count_tokens()` method |
| **`QADefectsGitHubConfig`** | Configuration for token limits and chunking |

### 2.3 Key Design Principle: No Data Duplication

Instead of creating a separate `GitHubPRRawData` model that mirrors `GitHubPRData`, we enhance the existing models:

```
BEFORE (rejected):
GitHubPRData ──copy──> GitHubPRRawData ──to_text()──> str
                       (duplicate data in memory)

AFTER (approved):
GitHubPRData ──to_text()──> str
             (no duplication, direct conversion)
```

This approach:
- Eliminates temporary memory doubling
- Reduces code complexity (fewer models to maintain)
- Uses existing well-tested models

---

## 3. Detailed Design

### 3.1 Enhanced Existing Models (No New `GitHubPRRawData`)

> **Design Decision**: Instead of creating a separate `GitHubPRRawData` model, we enhance the existing models in `qm_app/services/github_service/models/models.py` with `to_text()` methods for raw text conversion.

#### 3.1.1 Enhanced `FileChangeData`

**Location**: `qm_app/services/github_service/models/models.py`

Add `to_text()` method to existing `FileChangeData` class:

```python
@dataclass(frozen=True)
class FileChangeData:
    """
    Immutable data model for individual file changes within a commit or PR.
    
    ENHANCED: Added to_text() method for raw text conversion.
    """
    filename: str
    status: str  # "added", "removed", "modified", "renamed"
    additions: int = 0
    deletions: int = 0
    patch: Optional[str] = None
    patch_preview: Optional[str] = None
    previous_filename: Optional[str] = None

    # ... existing methods ...

    def to_text(self, include_patch: bool = True) -> str:
        """
        Convert to raw text representation for LLM consumption.
        
        NEW METHOD for chunking support.
        
        Args:
            include_patch: Whether to include full patch content
            
        Returns:
            Full text representation of the file change
        """
        lines = [
            f"File: {self.filename} ({self.status})",
            f"Changes: +{self.additions}/-{self.deletions}",
        ]
        if self.previous_filename:
            lines.append(f"Renamed from: {self.previous_filename}")
        if include_patch and self.patch:
            lines.append(f"Patch:\n{self.patch}")
        return "\n".join(lines)
```

#### 3.1.2 Enhanced `CommitActivityData`

**Location**: `qm_app/services/github_service/models/models.py`

Add `to_text()` method to existing `CommitActivityData` class:

```python
@dataclass(frozen=True)
class CommitActivityData:
    """
    Immutable data model for commit activity information.
    
    ENHANCED: Added to_text() method for raw text conversion.
    """
    sha: str
    message: str
    date: str
    repo: str
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    file_changes: tuple = field(default_factory=tuple)

    # ... existing methods ...

    def to_text(self, include_file_details: bool = True) -> str:
        """
        Convert to raw text representation for LLM consumption.
        
        NEW METHOD for chunking support.
        
        Args:
            include_file_details: Whether to include file change details
            
        Returns:
            Full text representation of the commit
        """
        lines = [
            f"Commit: {self.sha[:7]}",
            f"Date: {self.date}",
            f"Message: {self.message}",
            f"Stats: {self.files_changed} files, +{self.additions}/-{self.deletions}",
        ]
        if include_file_details and self.file_changes:
            lines.append("Files:")
            for fc in self.file_changes:
                lines.append(f"  - {fc.filename} ({fc.status}): +{fc.additions}/-{fc.deletions}")
        return "\n".join(lines)
```

#### 3.1.3 Enhanced `GitHubPRData`

**Location**: `qm_app/services/github_service/models/models.py`

Add `to_text()` and `to_summary_text()` methods to existing `GitHubPRData` class:

```python
@dataclass
class GitHubPRData:
    """
    Comprehensive data model for GitHub Pull Request information.
    
    ENHANCED: Added to_text() and to_summary_text() methods for raw text conversion.
    This eliminates the need for a separate GitHubPRRawData model.
    """
    success: bool
    pr_url: str
    pr_title: Optional[str] = None
    pr_body: Optional[str] = None
    pr_files: Optional[List] = None
    file_count: int = 0
    additions: int = 0
    deletions: int = 0
    pr_context: Optional[str] = None
    owner: Optional[str] = None
    repo: Optional[str] = None
    pr_number: Optional[str] = None
    error_message: Optional[str] = None
    author: Optional[str] = None
    state: Optional[str] = None
    excluded: bool = False
    file_details: Optional[List['FileChangeData']] = None
    commits: Optional[List['CommitActivityData']] = None
    fetched_at: datetime = field(default_factory=datetime.now)

    # ... existing methods ...

    def to_text(self, include_patches: bool = True, include_commits: bool = True) -> str:
        """
        Convert to full text representation for LLM consumption.
        
        NEW METHOD - Provides raw text access without creating duplicate model.
        
        Args:
            include_patches: Include full patch content (can be large)
            include_commits: Include commit details
            
        Returns:
            Full text representation of the PR
        """
        lines = [
            f"# Pull Request: {self.pr_title or '(No title)'}",
            f"URL: {self.pr_url}",
            f"Author: {self.author or 'Unknown'}",
            f"State: {self.state or 'unknown'}",
            f"Stats: {self.file_count} files, {len(self.commits or [])} commits, +{self.additions}/-{self.deletions}",
            "",
            "## Description",
            self.pr_body or "(No description)",
            "",
        ]
        
        if self.file_details:
            lines.append(f"## File Changes ({len(self.file_details)} files)")
            for fc in self.file_details:
                if include_patches:
                    lines.append(fc.to_text(include_patch=True))
                else:
                    lines.append(f"- {fc.filename} ({fc.status}): +{fc.additions}/-{fc.deletions}")
                lines.append("")
        
        if include_commits and self.commits:
            lines.append(f"## Commits ({len(self.commits)} commits)")
            for commit in self.commits:
                lines.append(commit.to_text(include_file_details=True))
                lines.append("")
        
        return "\n".join(lines)

    def to_summary_text(self) -> str:
        """
        Convert to summary text (no patches, no commit details).
        
        NEW METHOD - Useful for initial context before deciding to fetch chunks.
        Token-efficient representation for context window optimization.
        
        Returns:
            Summary text representation of the PR
        """
        return self.to_text(include_patches=False, include_commits=False)
```

### 3.2 Enhanced `GitHubPRItem` Model

**Location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_tool_models.py`

Update the existing `GitHubPRItem` class to reference `GitHubPRData` directly (no separate raw data model):

```python
from typing import Optional, List, Any
from pydantic import BaseModel, Field

# Import the existing model (not a new one)
from qm_app.services.github_service.models.models import GitHubPRData


class GitHubPRItem(BaseModel):
    """
    Data extracted from a single GitHub Pull Request.

    Used as an element in BatchPRResult.

    Enhanced with:
    - changed_files_details: LLM-friendly file change summaries
    - commits_summary: LLM-friendly commit summaries
    - excluded: Whether PR was excluded due to author filtering
    - pr_data: Optional reference to original GitHubPRData (for raw text access)
    - raw_data_token_count: Token count for pr_data.to_text() (0 if not computed)
    - raw_data_chunks: Pre-computed chunks when data exceeds token limit
    
    NOTE: We store a reference to GitHubPRData directly instead of creating
    a duplicate GitHubPRRawData model. Use pr_data.to_text() for raw access.
    """

    # Existing fields
    pr_url: str = Field(..., description="GitHub PR URL")
    title: str = Field("", description="PR title")
    body: str = Field("", description="PR description/body")
    state: str = Field("", description="PR state (open, closed, merged)")
    additions: int = Field(0, description="Lines added")
    deletions: int = Field(0, description="Lines deleted")
    changed_files: int = Field(0, description="Number of changed files")
    changed_files_details: List[str] = Field(
        default_factory=list,
        description="LLM-friendly summaries of each file change (from FileChangeData.to_llm_summary())",
    )
    commits_summary: List[str] = Field(
        default_factory=list,
        description="LLM-friendly summaries of commits (from CommitActivityData.get_llm_summary())",
    )
    comments_summary: str = Field("", description="Summary of PR review comments")
    merged: bool = Field(False, description="Whether PR was merged")
    excluded: bool = Field(False, description="Whether PR was excluded due to author filtering")
    success: bool = Field(True, description="Whether fetch succeeded for this PR")
    error_message: Optional[str] = Field(
        None, description="Error message if fetch failed"
    )

    # === NEW FIELDS FOR RAW DATA AND CHUNKING ===
    # NOTE: We use GitHubPRData directly, not a separate GitHubPRRawData
    pr_data: Optional[Any] = Field(
        None,
        description="Reference to original GitHubPRData for raw text access via to_text(). "
                    "Type is Any to avoid circular import; runtime type is GitHubPRData."
    )
    raw_data_token_count: int = Field(
        0,
        description="Token count for pr_data.to_text(). 0 if not computed or pr_data is None."
    )
    raw_data_chunks: List[str] = Field(
        default_factory=list,
        description="Pre-computed chunks when raw data exceeds token limit. Empty if within limit."
    )
    raw_data_chunk_token_limit: int = Field(
        0,
        description="Token limit used for chunking. 0 if not chunked."
    )

    class Config:
        arbitrary_types_allowed = True  # Allow GitHubPRData dataclass

    # === COMPUTED PROPERTIES ===
    @property
    def has_raw_data(self) -> bool:
        """Check if raw data is available (pr_data is set)."""
        return self.pr_data is not None

    @property
    def is_chunked(self) -> bool:
        """Check if raw data was chunked."""
        return len(self.raw_data_chunks) > 1

    @property
    def chunk_count(self) -> int:
        """Number of chunks (0 if not chunked, 1 if within limit)."""
        return len(self.raw_data_chunks)

    def get_raw_data_text(self) -> str:
        """Get full raw data text. Returns empty string if no pr_data."""
        if self.pr_data is None:
            return ""
        return self.pr_data.to_text()

    def get_raw_data_summary(self) -> str:
        """Get summary text (no patches). Returns empty string if no pr_data."""
        if self.pr_data is None:
            return ""
        return self.pr_data.to_summary_text()
```

### 3.3 New Utility: `PRDataChunker` (with Oversized Line Handling)

**Location**: `qm_app/services/qa_service/qa_defects_service/utils/pr_data_chunker.py`

> **CRITICAL FIX**: The `_split_large_file` method now handles single lines that exceed `max_chunk_tokens` (e.g., minified JS/CSS). This was identified as a MODERATE severity risk in the review.

```python
"""
PR Data Chunker - Intelligent chunking of GitHub PR data for LLM consumption.

Implements a hierarchical chunking strategy:
1. If total data fits within limit, return as single chunk
2. If not, chunk by logical sections (files, commits)
3. If individual sections are too large, chunk by content
4. **NEW**: If single lines exceed limit, truncate/force-split/placeholder

Uses LLMService for token counting with caching support.
"""

from typing import List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

from qm_app.services.llm.llm_service import LLMService, get_llm_service
from qm_app.services.github_service.models.models import GitHubPRData, FileChangeData
from qm_app.utils.logger import app_logger as logger


class OversizedLineStrategy(Enum):
    """
    Strategy for handling lines that exceed max_chunk_tokens.
    
    This addresses the MODERATE severity risk from review:
    "Single line (e.g., minified JS/CSS) exceeds max_chunk_tokens"
    """
    TRUNCATE = "truncate"      # Truncate with "[truncated: X tokens]" suffix
    FORCE_SPLIT = "force_split"  # Split mid-line into multiple chunks
    PLACEHOLDER = "placeholder"  # Replace entire line with placeholder


@dataclass(frozen=True)
class ChunkingConfig:
    """
    Configuration for PR data chunking.
    
    Attributes:
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
        overlap_tokens: Overlap between chunks for context continuity (default: 200)
        include_header_in_each_chunk: Whether to repeat PR header in each chunk (default: True)
        priority_order: Order of sections to include (default: files before commits)
        oversized_line_strategy: How to handle lines exceeding max_chunk_tokens (default: TRUNCATE)
        oversized_line_context_chars: Characters to preserve when truncating (default: 500)
    """
    max_chunk_tokens: int = 8000
    overlap_tokens: int = 200
    include_header_in_each_chunk: bool = True
    priority_order: Tuple[str, ...] = ("header", "files", "commits")
    # NEW: Oversized line handling configuration
    oversized_line_strategy: OversizedLineStrategy = OversizedLineStrategy.TRUNCATE
    oversized_line_context_chars: int = 500  # Chars to keep when truncating


class PRDataChunker:
    """
    Chunks GitHub PR data into LLM-digestible pieces.
    
    Implements a hierarchical chunking strategy:
    1. Try to fit everything in one chunk
    2. If not, separate files and commits into different chunks
    3. If individual files/commits are too large, split them
    4. **NEW**: Handle oversized single lines (minified code, etc.)
    
    Usage:
        >>> chunker = PRDataChunker(max_chunk_tokens=8000)
        >>> chunks, total = chunker.chunk(pr_data)
        >>> for i, chunk in enumerate(chunks):
        ...     result = await llm.analyze(chunk)
    """

    def __init__(
        self,
        config: Optional[ChunkingConfig] = None,
        llm_service: Optional[LLMService] = None,
    ):
        """
        Initialize PRDataChunker.
        
        Args:
            config: Chunking configuration (uses defaults if None)
            llm_service: LLMService instance for token counting (creates new if None)
        """
        self.config = config or ChunkingConfig()
        self.llm_service = llm_service or get_llm_service()

    def count_tokens(self, text: str) -> int:
        """Count tokens in text using LLMService."""
        return self.llm_service.count_tokens(text)

    def chunk(self, pr_data: GitHubPRData) -> Tuple[List[str], int]:
        """
        Chunk PR data into LLM-digestible pieces.
        
        Args:
            pr_data: The GitHubPRData to chunk (uses enhanced to_text() method)
            
        Returns:
            Tuple of (list of text chunks, total token count)
        """
        # Get full text representation using enhanced to_text()
        full_text = pr_data.to_text()
        total_tokens = self.count_tokens(full_text)
        
        # If within limit, return as single chunk
        if total_tokens <= self.config.max_chunk_tokens:
            logger.debug(f"PR {pr_data.pr_url} fits in single chunk ({total_tokens} tokens)")
            return [full_text], total_tokens
        
        logger.info(
            f"PR {pr_data.pr_url} requires chunking ({total_tokens} tokens > {self.config.max_chunk_tokens})"
        )
        
        # Build chunks hierarchically
        chunks = self._build_hierarchical_chunks(pr_data)
        
        return chunks, total_tokens

    def _build_header_chunk(self, pr_data: GitHubPRData) -> str:
        """Build the PR header chunk (metadata + description)."""
        lines = [
            f"# Pull Request: {pr_data.pr_title or '(No title)'}",
            f"URL: {pr_data.pr_url}",
            f"Author: {pr_data.author or 'Unknown'}",
            f"State: {pr_data.state or 'unknown'}",
            f"Stats: {pr_data.file_count} files, {len(pr_data.commits or [])} commits, +{pr_data.additions}/-{pr_data.deletions}",
            "",
            "## Description",
            pr_data.pr_body or "(No description)",
        ]
        return "\n".join(lines)

    # === Pure Helper Functions for Functional Decomposition ===

    def _create_continuation_header(
        self,
        pr_url: str,
        section_name: str,
        header_tokens: int,
    ) -> tuple[list[str], int]:
        """
        Create a continuation header for a new chunk.
        
        Pure function - no side effects.
        
        Returns:
            Tuple of (header_lines, initial_tokens)
        """
        if self.config.include_header_in_each_chunk:
            return (
                [f"[Continued from {pr_url}]", "", f"## {section_name}"],
                header_tokens,
            )
        return ([f"## {section_name}"], 50)

    def _process_single_file(
        self,
        file_change: "FileChangeData",
        current_tokens: int,
        max_tokens: int,
        available_per_chunk: int,
        header: str,
    ) -> tuple[str | None, int, list[str]]:
        """
        Process a single file and determine if it fits in current chunk.
        
        Pure function - returns new state, doesn't mutate.
        
        Returns:
            Tuple of (file_text_if_fits, new_token_count, overflow_chunks)
        """
        file_text = file_change.to_text(include_patch=True)
        file_tokens = self.count_tokens(file_text)
        
        if current_tokens + file_tokens <= max_tokens:
            return (file_text, current_tokens + file_tokens + 10, [])
        
        # File doesn't fit - check if it needs splitting
        if file_tokens > available_per_chunk:
            overflow = self._split_large_file(file_change, available_per_chunk, header)
            return (None, current_tokens, overflow)
        
        # File doesn't fit but doesn't need splitting - will go to next chunk
        return (None, current_tokens, [file_text])

    def _chunk_files_into_groups(
        self,
        pr_data: "GitHubPRData",
        header: str,
        header_tokens: int,
        max_tokens: int,
        available_per_chunk: int,
    ) -> list[str]:
        """
        Group file changes into appropriately-sized chunks.
        
        Functional approach: builds result list without mutating inputs.
        
        Returns:
            List of chunk strings containing file changes.
        """
        if not pr_data.file_details:
            return []
        
        chunks: list[str] = []
        current_lines = [header, "", "## File Changes"]
        current_tokens = header_tokens + 50
        pending_for_next_chunk: list[str] = []
        
        for fc in pr_data.file_details:
            file_text, new_tokens, overflow = self._process_single_file(
                fc, current_tokens, max_tokens, available_per_chunk, header
            )
            
            if file_text is not None:
                current_lines.extend([file_text, ""])
                current_tokens = new_tokens
            else:
                # Save current chunk if substantial
                if current_tokens > header_tokens + 100:
                    chunks.append("\n".join(current_lines))
                
                # Handle overflow (split files or files for next chunk)
                if overflow and self.count_tokens(overflow[0]) > available_per_chunk:
                    # These are split sub-chunks
                    chunks.extend(overflow)
                    current_lines, current_tokens = self._create_continuation_header(
                        pr_data.pr_url, "File Changes (continued)", header_tokens
                    )
                    current_lines = list(current_lines)
                else:
                    # Start new chunk with overflow file
                    current_lines, current_tokens = self._create_continuation_header(
                        pr_data.pr_url, "File Changes (continued)", header_tokens
                    )
                    current_lines = list(current_lines)
                    for file_txt in overflow:
                        current_lines.extend([file_txt, ""])
                        current_tokens += self.count_tokens(file_txt) + 10
        
        # Don't forget last chunk
        if current_tokens > header_tokens + 100:
            chunks.append("\n".join(current_lines))
        
        return chunks

    def _chunk_single_commit(
        self,
        commit: "CommitActivityData",
        current_tokens: int,
        max_tokens: int,
    ) -> tuple[str, int, bool]:
        """
        Process a single commit for chunking.
        
        Pure function.
        
        Returns:
            Tuple of (commit_text, token_count, fits_in_current_chunk)
        """
        commit_text = commit.to_text()
        commit_tokens = self.count_tokens(commit_text)
        fits = current_tokens + commit_tokens <= max_tokens
        return (commit_text, commit_tokens, fits)

    def _chunk_commits_into_groups(
        self,
        pr_data: "GitHubPRData",
        header_tokens: int,
        max_tokens: int,
    ) -> list[str]:
        """
        Group commits into appropriately-sized chunks.
        
        Functional approach: builds result list without mutating inputs.
        
        Returns:
            List of chunk strings containing commits.
        """
        if not pr_data.commits:
            return []
        
        chunks: list[str] = []
        current_lines, current_tokens = self._create_continuation_header(
            pr_data.pr_url,
            f"Commits ({len(pr_data.commits)} commits)",
            header_tokens,
        )
        current_lines = list(current_lines)
        
        for commit in pr_data.commits:
            commit_text, commit_tokens, fits = self._chunk_single_commit(
                commit, current_tokens, max_tokens
            )
            
            if fits:
                current_lines.extend([commit_text, ""])
                current_tokens += commit_tokens + 10
            else:
                # Save current chunk and start new one
                if current_tokens > 100:
                    chunks.append("\n".join(current_lines))
                
                current_lines, current_tokens = self._create_continuation_header(
                    pr_data.pr_url, "Commits (continued)", header_tokens
                )
                current_lines = list(current_lines)
                current_lines.extend([commit_text, ""])
                current_tokens += commit_tokens + 10
        
        # Don't forget last chunk
        if current_tokens > 100:
            chunks.append("\n".join(current_lines))
        
        return chunks

    def _build_hierarchical_chunks(self, pr_data: GitHubPRData) -> List[str]:
        """
        Build chunks using hierarchical strategy.
        
        Orchestrator function - delegates to pure helper functions.
        
        Strategy:
        1. Header always goes in chunk 1
        2. Files are grouped into chunks by token count
        3. Commits are grouped into chunks by token count
        4. Each chunk includes a reference header for context
        
        Returns:
            List of chunk strings.
        """
        header = self._build_header_chunk(pr_data)
        header_tokens = self.count_tokens(header)
        max_tokens = self.config.max_chunk_tokens
        
        # Calculate available space per chunk
        available_per_chunk = (
            max_tokens - header_tokens - 100
            if self.config.include_header_in_each_chunk
            else max_tokens
        )
        
        # Build file chunks
        file_chunks = self._chunk_files_into_groups(
            pr_data, header, header_tokens, max_tokens, available_per_chunk
        )
        
        # Build commit chunks
        commit_chunks = self._chunk_commits_into_groups(
            pr_data, header_tokens, max_tokens
        )
        
        return file_chunks + commit_chunks

    # === Pure Helper Functions for File Splitting ===

    def _create_file_metadata_placeholder(
        self,
        file_change: "FileChangeData",
    ) -> list[str]:
        """
        Create a placeholder chunk for files without patch content.
        
        Pure function - no side effects.
        
        Returns:
            List containing a single metadata placeholder string.
        """
        return [
            f"[Large file: {file_change.filename}]\n"
            f"Status: {file_change.status}\n"
            f"Changes: +{file_change.additions}/-{file_change.deletions}\n"
            "(Patch too large to include)"
        ]

    def _create_file_chunk_header(
        self,
        file_change: "FileChangeData",
    ) -> str:
        """
        Create the header for a file chunk.
        
        Pure function.
        
        Returns:
            Header string with file metadata.
        """
        return (
            f"File: {file_change.filename} ({file_change.status})\n"
            f"Changes: +{file_change.additions}/-{file_change.deletions}\n"
            "Patch:"
        )

    def _create_patch_continuation_header(
        self,
        filename: str,
    ) -> tuple[list[str], int]:
        """
        Create a continuation header for split file chunks.
        
        Pure function.
        
        Returns:
            Tuple of (header_lines, estimated_tokens)
        """
        header_lines = [f"[{filename} continued]", "Patch (continued):"]
        return (header_lines, self.count_tokens(header_lines[0]) + 50)

    def _process_patch_line(
        self,
        line: str,
        line_tokens: int,
        current_tokens: int,
        max_tokens: int,
        filename: str,
    ) -> tuple[str | None, int, list[str] | str | None]:
        """
        Process a single patch line and determine handling.
        
        Pure function - returns processing decision without mutation.
        
        Returns:
            Tuple of (line_if_fits, new_token_count, oversized_result_if_any)
        """
        # Check for oversized line
        if line_tokens > max_tokens:
            oversized_result = self._handle_oversized_line(
                line, line_tokens, max_tokens, filename
            )
            return (None, current_tokens, oversized_result)
        
        # Check if line fits in current chunk
        if current_tokens + line_tokens <= max_tokens:
            return (line, current_tokens + line_tokens + 1, None)
        
        # Line doesn't fit - needs new chunk
        return (None, current_tokens, line)

    def _split_large_file(
        self,
        file_change: FileChangeData,
        max_tokens: int,
        header: str,
    ) -> List[str]:
        """
        Split a large file patch into multiple chunks.
        
        Orchestrator function - delegates to pure helper functions.
        Handles oversized single lines (minified JS/CSS) using
        configurable strategy.
        
        Args:
            file_change: The file change data
            max_tokens: Maximum tokens per chunk
            header: PR header to include
            
        Returns:
            List of chunk strings
        """
        if not file_change.patch:
            return self._create_file_metadata_placeholder(file_change)
        
        chunks: list[str] = []
        file_header = self._create_file_chunk_header(file_change)
        file_header_tokens = self.count_tokens(file_header)
        
        current_lines = [file_header]
        current_tokens = file_header_tokens
        
        for line in file_change.patch.split('\n'):
            line_tokens = self.count_tokens(line)
            line_result, new_tokens, overflow = self._process_patch_line(
                line, line_tokens, current_tokens, max_tokens, file_change.filename
            )
            
            if line_result is not None:
                # Line fits in current chunk
                current_lines.append(line_result)
                current_tokens = new_tokens
            elif isinstance(overflow, list):
                # Oversized line with force-split - append current and sub-chunks
                if current_tokens > file_header_tokens:
                    chunks.append("\n".join(current_lines))
                chunks.extend(overflow)
                current_lines, current_tokens = self._create_patch_continuation_header(
                    file_change.filename
                )
                current_lines = list(current_lines)
            elif isinstance(overflow, str):
                # Either truncated/placeholder or normal line needing new chunk
                is_oversized_result = "truncated" in overflow.lower() or "too long" in overflow.lower()
                if is_oversized_result:
                    if current_tokens > file_header_tokens:
                        chunks.append("\n".join(current_lines))
                        current_lines, current_tokens = self._create_patch_continuation_header(
                            file_change.filename
                        )
                        current_lines = list(current_lines)
                    current_lines.append(overflow)
                    current_tokens += self.count_tokens(overflow) + 1
                else:
                    # Normal line that needs new chunk
                    chunks.append("\n".join(current_lines))
                    current_lines, current_tokens = self._create_patch_continuation_header(
                        file_change.filename
                    )
                    current_lines = list(current_lines)
                    current_lines.append(overflow)
                    current_tokens += self.count_tokens(overflow) + 1
        
        # Don't forget the last chunk
        if current_tokens > file_header_tokens:
            chunks.append("\n".join(current_lines))
        
        return chunks

    # === Pure Strategy Functions for Oversized Line Handling ===

    def _apply_placeholder_strategy(
        self,
        line_tokens: int,
        filename: str,
    ) -> str:
        """
        Apply placeholder strategy for oversized lines.
        
        Pure function - returns placeholder string.
        
        Returns:
            Placeholder string describing the oversized content.
        """
        return f"[Content too long: {line_tokens} tokens - likely minified code in {filename}]"

    def _apply_truncate_strategy(
        self,
        line: str,
        line_tokens: int,
        context_chars: int,
    ) -> str:
        """
        Apply truncate strategy for oversized lines.
        
        Pure function - keeps beginning and end, truncates middle.
        
        Returns:
            Truncated string with preserved context.
        """
        if len(line) <= context_chars * 2:
            # Line is short in chars but high in tokens (unusual encoding?)
            return f"[Truncated: {line_tokens} tokens]\n{line[:context_chars]}..."
        
        # Keep first N and last N characters
        return (
            f"{line[:context_chars]}\n"
            f"[...truncated {line_tokens} tokens ({len(line)} chars)...]\n"
            f"{line[-context_chars:]}"
        )

    def _apply_force_split_strategy(
        self,
        line: str,
        line_tokens: int,
        max_tokens: int,
        filename: str,
    ) -> list[str]:
        """
        Apply force-split strategy for oversized lines.
        
        Pure function - splits line into multiple chunks by characters.
        
        Returns:
            List of chunk strings.
        """
        # Estimate chars per chunk based on token ratio
        chars_per_token = len(line) / line_tokens
        chars_per_chunk = int((max_tokens - 100) * chars_per_token)  # 100 token buffer
        
        return [
            f"[{filename} - oversized line part {i + 1}]\n{line[pos:pos + chars_per_chunk]}"
            for i, pos in enumerate(range(0, len(line), chars_per_chunk))
        ]

    def _handle_oversized_line(
        self,
        line: str,
        line_tokens: int,
        max_tokens: int,
        filename: str,
    ) -> str | List[str]:
        """
        Handle a single line that exceeds max_chunk_tokens.
        
        Dispatcher function - routes to appropriate strategy handler.
        Addresses review feedback about minified JS/CSS.
        
        Args:
            line: The oversized line content
            line_tokens: Token count of the line
            max_tokens: Maximum allowed tokens
            filename: Filename for context in messages
            
        Returns:
            Either a single processed string (truncate/placeholder) 
            or list of strings (force-split)
        """
        strategy = self.config.oversized_line_strategy
        
        logger.warning(
            f"Oversized line detected in {filename}: {line_tokens} tokens > {max_tokens} max. "
            f"Applying strategy: {strategy.value}"
        )
        
        if strategy == OversizedLineStrategy.PLACEHOLDER:
            return self._apply_placeholder_strategy(line_tokens, filename)
        
        if strategy == OversizedLineStrategy.TRUNCATE:
            return self._apply_truncate_strategy(
                line, line_tokens, self.config.oversized_line_context_chars
            )
        
        if strategy == OversizedLineStrategy.FORCE_SPLIT:
            chunks = self._apply_force_split_strategy(
                line, line_tokens, max_tokens, filename
            )
            logger.info(f"Force-split oversized line into {len(chunks)} chunks")
            return chunks
        
        # Fallback to placeholder
        return f"[Content too long: {line_tokens} tokens]"


# === Singleton Factory ===

_chunker_instance: Optional[PRDataChunker] = None


def get_pr_data_chunker(
    config: Optional[ChunkingConfig] = None,
    llm_service: Optional[LLMService] = None,
) -> PRDataChunker:
    """
    Get PRDataChunker instance.
    
    Creates a new instance with provided config, or returns cached instance
    with default config.
    
    Args:
        config: Optional chunking configuration
        llm_service: Optional LLMService instance
        
    Returns:
        PRDataChunker instance
    """
    global _chunker_instance
    
    if config is not None or llm_service is not None:
        # Custom config, create new instance
        return PRDataChunker(config=config, llm_service=llm_service)
    
    if _chunker_instance is None:
        _chunker_instance = PRDataChunker()
    
    return _chunker_instance
```

### 3.4 Configuration Updates

**File**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_config_models.py`

Add to `QADefectsGitHubConfig`:

```python
from dataclasses import dataclass
from typing import Optional
from qm_app.services.qa_service.qa_defects_service.utils.pr_data_chunker import OversizedLineStrategy


@dataclass(frozen=True)
class QADefectsRawDataConfig:
    """
    Configuration for GitHub PR raw data handling.
    
    Attributes:
        include_pr_data: Whether to include pr_data reference (default: True)
        compute_token_count: Whether to compute token counts (default: True)
        auto_chunk: Whether to auto-chunk large PRs (default: True)
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
        chunk_overlap_tokens: Overlap between chunks (default: 200)
        oversized_line_strategy: How to handle lines exceeding token limit (default: truncate)
        oversized_line_context_chars: Chars to preserve when truncating (default: 500)
    """
    include_pr_data: bool = True  # Renamed from include_raw_data for clarity
    compute_token_count: bool = True
    auto_chunk: bool = True
    max_chunk_tokens: int = 8000
    chunk_overlap_tokens: int = 200
    # NEW: Oversized line handling (addresses review feedback)
    oversized_line_strategy: str = "truncate"  # truncate, force_split, placeholder
    oversized_line_context_chars: int = 500

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "QADefectsRawDataConfig":
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        raw_data_config = config.get("github", {}).get("raw_data", {})

        return cls(
            include_pr_data=raw_data_config.get("include_pr_data", True),
            compute_token_count=raw_data_config.get("compute_token_count", True),
            auto_chunk=raw_data_config.get("auto_chunk", True),
            max_chunk_tokens=raw_data_config.get("max_chunk_tokens", 8000),
            chunk_overlap_tokens=raw_data_config.get("chunk_overlap_tokens", 200),
            oversized_line_strategy=raw_data_config.get("oversized_line_strategy", "truncate"),
            oversized_line_context_chars=raw_data_config.get("oversized_line_context_chars", 500),
        )
    
    def get_oversized_strategy_enum(self) -> OversizedLineStrategy:
        """Convert string strategy to enum."""
        return OversizedLineStrategy(self.oversized_line_strategy)
```

**File**: `config/qa_defects_service.yaml`

Add new section:

```yaml
# GitHub PR configuration
github:
  # Existing config...
  exclude_authors:
    - pchen_mstr
    - bxu_mstr
    # ... etc

  # NEW: Raw data handling configuration
  raw_data:
    # Whether to include pr_data reference in GitHubPRItem
    # (provides access to GitHubPRData.to_text() for raw content)
    include_pr_data: true
    
    # Whether to compute token counts for raw data
    compute_token_count: true
    
    # Whether to auto-chunk large PRs
    auto_chunk: true
    
    # Maximum tokens per chunk (default: 8000 for GPT-4 context)
    max_chunk_tokens: 8000
    
    # Overlap tokens between chunks for context continuity
    chunk_overlap_tokens: 200
    
    # === NEW: Oversized Line Handling (addresses review risk) ===
    # Strategy for handling single lines that exceed max_chunk_tokens
    # (e.g., minified JS/CSS files)
    # Options:
    #   - "truncate": Keep first/last N chars, truncate middle (default)
    #   - "force_split": Split line into multiple chunks (preserves all content)
    #   - "placeholder": Replace with "[Content too long: X tokens]"
    oversized_line_strategy: truncate
    
    # Characters to preserve at start/end when using truncate strategy
    oversized_line_context_chars: 500
```

### 3.5 Updated `_create_successful_pr_item` Function

**File**: `qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py`

> **NOTE**: Uses `GitHubPRData` directly - no separate `GitHubPRRawData` conversion needed.

```python
# === Pure Helper Functions for PR Item Creation ===

def _build_base_pr_item(pr_data: "GitHubPRData") -> GitHubPRItem:
    """
    Build the base GitHubPRItem with core fields from PR data.
    
    Pure function - no side effects.
    
    Args:
        pr_data: GitHubPRData with success=True
        
    Returns:
        GitHubPRItem with basic fields populated.
    """
    return GitHubPRItem(
        pr_url=pr_data.pr_url,
        title=pr_data.pr_title or "",
        body=pr_data.pr_body or "",
        state=pr_data.state or "",
        additions=pr_data.additions or 0,
        deletions=pr_data.deletions or 0,
        changed_files=pr_data.file_count or 0,
        changed_files_details=_generate_file_change_summaries(pr_data.file_details),
        commits_summary=_generate_commit_summaries(pr_data.commits),
        comments_summary="",  # Not fetched in current implementation
        merged=pr_data.state == "merged",
        excluded=pr_data.excluded or False,
        success=True,
        error_message=None,
    )


def _compute_raw_data_token_count(
    pr_data: "GitHubPRData",
    chunker: "PRDataChunker",
) -> int:
    """
    Compute token count for PR raw data.
    
    Pure function - returns token count.
    
    Args:
        pr_data: GitHubPRData to count tokens for
        chunker: PRDataChunker for token counting
        
    Returns:
        Token count for pr_data.to_text()
    """
    return chunker.count_tokens(pr_data.to_text())


def _build_chunking_config(
    raw_data_config: "QADefectsRawDataConfig",
) -> "ChunkingConfig":
    """
    Build ChunkingConfig from QADefectsRawDataConfig.
    
    Pure function - constructs config object.
    
    Args:
        raw_data_config: Raw data configuration
        
    Returns:
        ChunkingConfig for the chunker.
    """
    from qm_app.services.qa_service.qa_defects_service.utils.pr_data_chunker import (
        ChunkingConfig,
    )
    
    return ChunkingConfig(
        max_chunk_tokens=raw_data_config.max_chunk_tokens,
        overlap_tokens=raw_data_config.chunk_overlap_tokens,
        oversized_line_strategy=raw_data_config.get_oversized_strategy_enum(),
        oversized_line_context_chars=raw_data_config.oversized_line_context_chars,
    )


def _apply_raw_data_enhancements(
    item: GitHubPRItem,
    pr_data: "GitHubPRData",
    raw_data_config: "QADefectsRawDataConfig",
) -> GitHubPRItem:
    """
    Apply raw data enhancements to GitHubPRItem.
    
    Adds pr_data reference, token count, and chunking.
    Uses functional approach - returns modified item.
    
    Args:
        item: Base GitHubPRItem to enhance
        pr_data: Original GitHubPRData
        raw_data_config: Configuration for enhancements
        
    Returns:
        Enhanced GitHubPRItem (same instance, modified)
    """
    from qm_app.services.qa_service.qa_defects_service.utils.pr_data_chunker import (
        get_pr_data_chunker,
    )
    
    if not raw_data_config.include_pr_data:
        return item
    
    item.pr_data = pr_data
    
    if not raw_data_config.compute_token_count:
        return item
    
    chunker = get_pr_data_chunker()
    item.raw_data_token_count = _compute_raw_data_token_count(pr_data, chunker)
    
    # Auto-chunk if configured and exceeds limit
    should_chunk = (
        raw_data_config.auto_chunk
        and item.raw_data_token_count > raw_data_config.max_chunk_tokens
    )
    
    if should_chunk:
        config = _build_chunking_config(raw_data_config)
        chunker = get_pr_data_chunker(config=config)
        chunks, _ = chunker.chunk(pr_data)
        item.raw_data_chunks = chunks
        item.raw_data_chunk_token_limit = raw_data_config.max_chunk_tokens
    
    return item


def _create_successful_pr_item(
    pr_data: "GitHubPRData",
    raw_data_config: Optional["QADefectsRawDataConfig"] = None,
) -> GitHubPRItem:
    """
    Create a GitHubPRItem from successful PR data.
    
    Orchestrator function - delegates to pure helper functions.

    Args:
        pr_data: GitHubPRData with success=True
        raw_data_config: Configuration for raw data handling (uses defaults if None)

    Returns:
        GitHubPRItem populated with PR data, LLM summaries, and optionally pr_data reference
        
    NOTE: Uses GitHubPRData.to_text() directly instead of creating a separate
    GitHubPRRawData model. This avoids memory duplication.
    """
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
        QADefectsRawDataConfig,
    )
    
    # Build base item
    item = _build_base_pr_item(pr_data)
    
    # Apply raw data config (use defaults if not provided)
    config = raw_data_config or QADefectsRawDataConfig()
    
    # Apply raw data enhancements
    return _apply_raw_data_enhancements(item, pr_data, config)
```
---

## 4. Downstream LLM Consumption Pattern

### 4.1 Agent Usage Example

> **NOTE**: Uses `pr_item.pr_data.to_text()` via helper methods - no separate raw data model.

```python
async def analyze_pr_with_raw_data(
    pr_item: GitHubPRItem,
    llm_service: LLMService,
    max_context_tokens: int = 16000,
) -> str:
    """
    Analyze PR using raw data, handling chunking if necessary.
    
    Args:
        pr_item: GitHubPRItem with pr_data reference
        llm_service: LLM service for analysis
        max_context_tokens: Maximum context window
        
    Returns:
        Analysis result string
    """
    if not pr_item.has_raw_data:
        # Fallback to summaries (pr_data not included)
        return await analyze_pr_with_summaries(pr_item, llm_service)
    
    # Check if raw data fits in context
    if pr_item.raw_data_token_count <= max_context_tokens:
        # Single-shot analysis - uses pr_data.to_text() via helper
        prompt = f"""
        Analyze this Pull Request in detail:
        
        {pr_item.get_raw_data_text()}
        
        Provide:
        1. Key changes summary
        2. Potential risks or issues
        3. Testing recommendations
        """
        return await llm_service.ainvoke_with_cache(prompt)
    
    # Chunked analysis
    if not pr_item.is_chunked:
        # Shouldn't happen if auto_chunk is enabled, but handle gracefully
        return await analyze_pr_with_summaries(pr_item, llm_service)
    
    # Process chunks and aggregate results
    # NOTE: Chunks may contain "[Content too long: X tokens]" placeholders
    # for oversized lines (minified code) - this is expected behavior
    chunk_analyses = []
    for i, chunk in enumerate(pr_item.raw_data_chunks):
        prompt = f"""
        Analyze this section of a Pull Request (Part {i + 1} of {pr_item.chunk_count}):
        
        {chunk}
        
        Provide key observations for this section.
        Note: "[Content too long]" placeholders indicate minified/large content.
        """
        analysis = await llm_service.ainvoke_with_cache(prompt)
        chunk_analyses.append(analysis)
    
    # Synthesize chunk analyses
    synthesis_prompt = f"""
    Synthesize these partial analyses of a Pull Request into a cohesive summary:
    
    PR: {pr_item.title}
    URL: {pr_item.pr_url}
    
    Partial Analyses:
    {chr(10).join(f"--- Part {i+1} ---{chr(10)}{a}" for i, a in enumerate(chunk_analyses))}
    
    Provide:
    1. Unified key changes summary
    2. Combined risk assessment
    3. Overall testing recommendations
    """
    return await llm_service.ainvoke_with_cache(synthesis_prompt)
```

### 4.2 Graceful Degradation

```python
def get_best_pr_content(pr_item: GitHubPRItem, max_tokens: int) -> str:
    """
    Get the best available PR content within token limits.
    
    Priority:
    1. Full pr_data.to_text() if fits
    2. Summary text (no patches) if fits
    3. First N chunks that fit
    4. LLM-friendly summaries (always fits)
    
    Args:
        pr_item: GitHubPRItem
        max_tokens: Maximum tokens
        
    Returns:
        Best content string within limits
    """
    from qm_app.services.llm.llm_service import get_llm_service
    llm = get_llm_service()
    
    # Option 1: Full raw data (via pr_data.to_text())
    if pr_item.has_raw_data:
        if pr_item.raw_data_token_count <= max_tokens:
            return pr_item.get_raw_data_text()
        
        # Option 2: Summary (no patches) - uses pr_data.to_summary_text()
        summary = pr_item.get_raw_data_summary()
        summary_tokens = llm.count_tokens(summary)
        if summary_tokens <= max_tokens:
            return summary
        
        # Option 3: First N chunks
        if pr_item.is_chunked:
            selected_chunks = []
            current_tokens = 0
            for chunk in pr_item.raw_data_chunks:
                chunk_tokens = llm.count_tokens(chunk)
                if current_tokens + chunk_tokens <= max_tokens:
                    selected_chunks.append(chunk)
                    current_tokens += chunk_tokens
                else:
                    break
            if selected_chunks:
                return "\n\n---\n\n".join(selected_chunks)
    
    # Option 4: Fallback to LLM-friendly summaries (always works)
    return f"""
PR: {pr_item.title}
URL: {pr_item.pr_url}
State: {pr_item.state}
Stats: {pr_item.changed_files} files, +{pr_item.additions}/-{pr_item.deletions}

File Changes:
{chr(10).join(pr_item.changed_files_details)}

Commits:
{chr(10).join(pr_item.commits_summary)}
"""
```

---

## 5. Test Strategy

### 5.1 Unit Tests for Enhanced `GitHubPRData.to_text()`

> **NOTE**: Tests are for enhanced existing models, NOT separate `GitHubPRRawData`.

**File**: `qm_app/services/github_service/tests/test_github_pr_data_to_text.py`

```python
import pytest
from datetime import datetime
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    FileChangeData,
    CommitActivityData,
)


class TestFileChangeDataToText:
    """Tests for enhanced FileChangeData.to_text() method."""
    
    def test_to_text_basic(self):
        """Test basic text conversion."""
        fc = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5,
        )
        text = fc.to_text()
        assert "src/api.py" in text
        assert "modified" in text
        assert "+10/-5" in text
    
    def test_to_text_with_patch(self):
        """Test text conversion with patch content."""
        fc = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5,
            patch="@@ -1,5 +1,7 @@\n+import logging\n",
        )
        text = fc.to_text(include_patch=True)
        assert "Patch:" in text
        assert "@@ -1,5 +1,7 @@" in text
    
    def test_to_text_without_patch(self):
        """Test text conversion without patch."""
        fc = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5,
            patch="@@ -1,5 +1,7 @@\n+import logging\n",
        )
        text = fc.to_text(include_patch=False)
        assert "Patch:" not in text
        assert "@@" not in text
    
    def test_to_text_with_rename(self):
        """Test text conversion for renamed file."""
        fc = FileChangeData(
            filename="src/new_api.py",
            status="renamed",
            previous_filename="src/old_api.py",
        )
        text = fc.to_text()
        assert "Renamed from: src/old_api.py" in text


class TestCommitActivityDataToText:
    """Tests for enhanced CommitActivityData.to_text() method."""
    
    def test_to_text_basic(self):
        """Test basic text conversion."""
        commit = CommitActivityData(
            sha="abc1234567890",
            message="Fix critical bug",
            date="2026-01-24T10:00:00Z",
            repo="org/repo",
            files_changed=3,
            additions=25,
            deletions=10,
        )
        text = commit.to_text()
        assert "abc1234" in text
        assert "Fix critical bug" in text
        assert "3 files" in text
    
    def test_to_text_with_file_changes(self):
        """Test text conversion with file changes."""
        commit = CommitActivityData(
            sha="abc1234567890",
            message="Add feature",
            date="2026-01-24T10:00:00Z",
            repo="org/repo",
            file_changes=(
                FileChangeData(filename="src/a.py", status="added", additions=50),
                FileChangeData(filename="src/b.py", status="modified", additions=10, deletions=5),
            ),
        )
        text = commit.to_text(include_file_details=True)
        assert "src/a.py" in text
        assert "src/b.py" in text


class TestGitHubPRDataToText:
    """Tests for enhanced GitHubPRData.to_text() method."""
    
    @pytest.fixture
    def sample_pr_data(self) -> GitHubPRData:
        """Create sample PR data for testing."""
        return GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/123",
            pr_title="Add new feature",
            pr_body="This PR adds a new feature for...",
            author="developer",
            state="open",
            additions=100,
            deletions=20,
            file_count=5,
            file_details=[
                FileChangeData(
                    filename="src/feature.py",
                    status="added",
                    additions=80,
                    patch="@@ -0,0 +1,80 @@\n+# New feature\n...",
                ),
            ],
            commits=[
                CommitActivityData(
                    sha="abc1234",
                    message="Initial implementation",
                    date="2026-01-24T10:00:00Z",
                    repo="org/repo",
                    files_changed=3,
                ),
            ],
        )
    
    def test_to_text_full(self, sample_pr_data):
        """Test full text conversion."""
        text = sample_pr_data.to_text()
        assert "# Pull Request: Add new feature" in text
        assert "https://github.com/org/repo/pull/123" in text
        assert "developer" in text
        assert "## Description" in text
        assert "## File Changes" in text
        assert "## Commits" in text
    
    def test_to_text_no_patches(self, sample_pr_data):
        """Test text conversion without patches."""
        text = sample_pr_data.to_text(include_patches=False)
        assert "src/feature.py" in text
        assert "@@" not in text  # No patch content
    
    def test_to_text_no_commits(self, sample_pr_data):
        """Test text conversion without commits."""
        text = sample_pr_data.to_text(include_commits=False)
        assert "## Commits" not in text
    
    def test_to_summary_text(self, sample_pr_data):
        """Test summary text conversion."""
        summary = sample_pr_data.to_summary_text()
        assert "Add new feature" in summary
        assert "@@" not in summary  # No patch content
        assert "Initial implementation" not in summary  # No commit details
```

### 5.2 Unit Tests for `PRDataChunker` (with Oversized Line Handling)

**File**: `qm_app/services/qa_service/qa_defects_service/tests/test_pr_data_chunker.py`

```python
import pytest
from unittest.mock import MagicMock, patch

from qm_app.services.qa_service.qa_defects_service.utils.pr_data_chunker import (
    PRDataChunker,
    ChunkingConfig,
    OversizedLineStrategy,
    get_pr_data_chunker,
)
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    FileChangeData,
    CommitActivityData,
)


class TestPRDataChunker:
    """Tests for PRDataChunker."""
    
    @pytest.fixture
    def mock_llm_service(self):
        """Mock LLMService for testing."""
        mock = MagicMock()
        # Simple token count: 1 token per 4 characters
        mock.count_tokens.side_effect = lambda text: len(text) // 4
        return mock
    
    @pytest.fixture
    def chunker(self, mock_llm_service):
        """Create chunker with mock LLM service."""
        config = ChunkingConfig(max_chunk_tokens=100)  # Small limit for testing
        return PRDataChunker(config=config, llm_service=mock_llm_service)
    
    def test_small_pr_single_chunk(self, chunker):
        """Test that small PRs return single chunk."""
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="Small fix",
            pr_body="Fix bug",
            file_count=1,
        )
        
        chunks, total_tokens = chunker.chunk(pr_data)
        
        assert len(chunks) == 1
        assert total_tokens > 0
    
    def test_large_pr_multiple_chunks(self, chunker, mock_llm_service):
        """Test that large PRs are chunked."""
        # Create large raw data
        large_patch = "+" * 1000  # Large patch content
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="Large PR",
            pr_body="A" * 500,  # Large body
            file_count=3,
            file_details=[
                FileChangeData(
                    filename=f"src/file{i}.py",
                    status="modified",
                    additions=100,
                    patch=large_patch,
                )
                for i in range(3)
            ],
        )
        
        chunks, total_tokens = chunker.chunk(pr_data)
        
        assert len(chunks) > 1
        assert total_tokens > chunker.config.max_chunk_tokens
    
    def test_chunk_token_limit_respected(self, mock_llm_service):
        """Test that chunks respect token limit."""
        config = ChunkingConfig(max_chunk_tokens=500)
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)
        
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR",
            pr_body="Body",
            file_details=[
                FileChangeData(
                    filename=f"src/file{i}.py",
                    status="modified",
                    patch="x" * 200,
                )
                for i in range(10)
            ],
        )
        
        chunks, _ = chunker.chunk(pr_data)
        
        for chunk in chunks:
            chunk_tokens = mock_llm_service.count_tokens(chunk)
            # Allow some margin for headers
            assert chunk_tokens <= config.max_chunk_tokens + 50


class TestOversizedLineHandling:
    """
    Tests for oversized line handling (minified JS/CSS).
    
    CRITICAL: These tests verify the fix for the MODERATE severity
    risk identified in the review.
    """
    
    @pytest.fixture
    def mock_llm_service(self):
        """Mock LLMService for testing."""
        mock = MagicMock()
        mock.count_tokens.side_effect = lambda text: len(text) // 4
        return mock
    
    def test_oversized_line_truncate_strategy(self, mock_llm_service):
        """Test TRUNCATE strategy for oversized lines."""
        config = ChunkingConfig(
            max_chunk_tokens=100,
            oversized_line_strategy=OversizedLineStrategy.TRUNCATE,
            oversized_line_context_chars=50,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)
        
        # Create file with oversized line (simulating minified JS)
        minified_line = "a" * 2000  # Way over 100 token limit
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR with minified JS",
            pr_body="Contains minified code",
            file_details=[
                FileChangeData(
                    filename="dist/bundle.min.js",
                    status="modified",
                    patch=f"+{minified_line}",
                ),
            ],
        )
        
        chunks, _ = chunker.chunk(pr_data)
        
        # Should contain truncation marker
        all_content = "\n".join(chunks)
        assert "truncated" in all_content.lower() or "..." in all_content
    
    def test_oversized_line_placeholder_strategy(self, mock_llm_service):
        """Test PLACEHOLDER strategy for oversized lines."""
        config = ChunkingConfig(
            max_chunk_tokens=100,
            oversized_line_strategy=OversizedLineStrategy.PLACEHOLDER,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)
        
        minified_line = "x" * 2000
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR",
            file_details=[
                FileChangeData(
                    filename="dist/app.min.css",
                    status="modified",
                    patch=f"+{minified_line}",
                ),
            ],
        )
        
        chunks, _ = chunker.chunk(pr_data)
        
        # Should contain placeholder
        all_content = "\n".join(chunks)
        assert "Content too long" in all_content
        assert "tokens" in all_content
    
    def test_oversized_line_force_split_strategy(self, mock_llm_service):
        """Test FORCE_SPLIT strategy for oversized lines."""
        config = ChunkingConfig(
            max_chunk_tokens=100,
            oversized_line_strategy=OversizedLineStrategy.FORCE_SPLIT,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)
        
        minified_line = "y" * 2000
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR",
            file_details=[
                FileChangeData(
                    filename="dist/vendor.min.js",
                    status="modified",
                    patch=f"+{minified_line}",
                ),
            ],
        )
        
        chunks, _ = chunker.chunk(pr_data)
        
        # Force split should create multiple chunks
        assert len(chunks) > 1
        # Should contain "part" markers
        all_content = "\n".join(chunks)
        assert "part" in all_content.lower()
    
    def test_normal_lines_not_affected(self, mock_llm_service):
        """Test that normal-sized lines are not modified."""
        config = ChunkingConfig(
            max_chunk_tokens=500,
            oversized_line_strategy=OversizedLineStrategy.PLACEHOLDER,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)
        
        normal_patch = "@@ -1,5 +1,7 @@\n+import logging\n+from typing import List"
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="Normal PR",
            file_details=[
                FileChangeData(
                    filename="src/api.py",
                    status="modified",
                    patch=normal_patch,
                ),
            ],
        )
        
        chunks, _ = chunker.chunk(pr_data)
        
        all_content = "\n".join(chunks)
        # Should NOT contain placeholder for normal content
        assert "Content too long" not in all_content
        # Original content should be present
        assert "import logging" in all_content


class TestChunkingConfig:
    """Tests for ChunkingConfig."""
    
    def test_default_values(self):
        """Test default configuration values."""
        config = ChunkingConfig()
        assert config.max_chunk_tokens == 8000
        assert config.overlap_tokens == 200
        assert config.include_header_in_each_chunk is True
        assert config.oversized_line_strategy == OversizedLineStrategy.TRUNCATE
        assert config.oversized_line_context_chars == 500
    
    def test_custom_values(self):
        """Test custom configuration values."""
        config = ChunkingConfig(
            max_chunk_tokens=4000,
            overlap_tokens=100,
            include_header_in_each_chunk=False,
            oversized_line_strategy=OversizedLineStrategy.PLACEHOLDER,
            oversized_line_context_chars=200,
        )
        assert config.max_chunk_tokens == 4000
        assert config.overlap_tokens == 100
        assert config.include_header_in_each_chunk is False
        assert config.oversized_line_strategy == OversizedLineStrategy.PLACEHOLDER
        assert config.oversized_line_context_chars == 200


class TestGetPRDataChunker:
    """Tests for singleton factory."""
    
    def test_returns_default_instance(self):
        """Test that factory returns consistent instance."""
        chunker1 = get_pr_data_chunker()
        chunker2 = get_pr_data_chunker()
        assert chunker1 is not None
        assert chunker2 is not None
    
    def test_returns_custom_instance_with_config(self):
        """Test that factory returns new instance with custom config."""
        config = ChunkingConfig(
            max_chunk_tokens=4000,
            oversized_line_strategy=OversizedLineStrategy.FORCE_SPLIT,
        )
        chunker = get_pr_data_chunker(config=config)
        assert chunker.config.max_chunk_tokens == 4000
        assert chunker.config.oversized_line_strategy == OversizedLineStrategy.FORCE_SPLIT
```

### 5.3 Integration Tests

**File**: `qm_app/services/qa_service/qa_defects_service/tests/test_pr_raw_data_integration.py`

```python
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
    _create_successful_pr_item,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsRawDataConfig,
)
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    FileChangeData,
    CommitActivityData,
)


class TestCreateSuccessfulPRItemWithRawData:
    """Integration tests for PR item creation with pr_data reference."""
    
    @pytest.fixture
    def sample_pr_data(self):
        """Create real GitHubPRData for testing."""
        return GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/123",
            pr_title="Test PR",
            pr_body="Test body",
            file_count=2,
            additions=50,
            deletions=10,
            state="open",
            author="developer",
            file_details=[
                FileChangeData(
                    filename="src/a.py",
                    status="modified",
                    additions=30,
                    deletions=5,
                    patch="@@ -1,5 +1,7 @@\n+import logging\n",
                ),
                FileChangeData(
                    filename="src/b.py",
                    status="added",
                    additions=20,
                ),
            ],
            commits=[
                CommitActivityData(
                    sha="abc1234",
                    message="Add feature",
                    date="2026-01-24T10:00:00Z",
                    repo="org/repo",
                ),
            ],
        )
    
    @patch("qm_app.services.qa_service.qa_defects_service.tools.standard_tools.get_pr_data_chunker")
    def test_creates_item_with_pr_data_reference(self, mock_get_chunker, sample_pr_data):
        """Test that pr_data reference is included when configured."""
        # Mock chunker
        mock_chunker = MagicMock()
        mock_chunker.count_tokens.return_value = 500
        mock_get_chunker.return_value = mock_chunker
        
        config = QADefectsRawDataConfig(
            include_pr_data=True,
            compute_token_count=True,
            auto_chunk=False,
        )
        
        item = _create_successful_pr_item(sample_pr_data, raw_data_config=config)
        
        # pr_data is stored directly (NOT as separate GitHubPRRawData)
        assert item.has_raw_data
        assert item.pr_data is not None
        assert item.pr_data is sample_pr_data  # Same object reference
        assert item.raw_data_token_count == 500
        
        # Verify to_text() works via helper
        raw_text = item.get_raw_data_text()
        assert "Test PR" in raw_text
        assert "src/a.py" in raw_text
    
    @patch("qm_app.services.qa_service.qa_defects_service.tools.standard_tools.get_pr_data_chunker")
    def test_creates_item_without_pr_data(self, mock_get_chunker, sample_pr_data):
        """Test that pr_data is excluded when not configured."""
        config = QADefectsRawDataConfig(
            include_pr_data=False,
        )
        
        item = _create_successful_pr_item(sample_pr_data, raw_data_config=config)
        
        assert not item.has_raw_data
        assert item.pr_data is None
        assert item.raw_data_token_count == 0
    
    @patch("qm_app.services.qa_service.qa_defects_service.tools.standard_tools.get_pr_data_chunker")
    def test_auto_chunks_large_pr(self, mock_get_chunker, sample_pr_data):
        """Test that large PRs are auto-chunked."""
        # Mock chunker to indicate large token count
        mock_chunker = MagicMock()
        mock_chunker.count_tokens.return_value = 10000  # Exceeds default limit
        mock_chunker.chunk.return_value = (["chunk1", "chunk2", "chunk3"], 10000)
        mock_get_chunker.return_value = mock_chunker
        
        config = QADefectsRawDataConfig(
            include_pr_data=True,
            compute_token_count=True,
            auto_chunk=True,
            max_chunk_tokens=8000,
        )
        
        item = _create_successful_pr_item(sample_pr_data, raw_data_config=config)
        
        assert item.is_chunked
        assert item.chunk_count == 3
        assert item.raw_data_chunk_token_limit == 8000
    
    @patch("qm_app.services.qa_service.qa_defects_service.tools.standard_tools.get_pr_data_chunker")
    def test_oversized_line_strategy_passed_to_chunker(self, mock_get_chunker, sample_pr_data):
        """Test that oversized line strategy is passed to chunker."""
        mock_chunker = MagicMock()
        mock_chunker.count_tokens.return_value = 10000
        mock_chunker.chunk.return_value = (["chunk1"], 10000)
        mock_get_chunker.return_value = mock_chunker
        
        config = QADefectsRawDataConfig(
            include_pr_data=True,
            compute_token_count=True,
            auto_chunk=True,
            max_chunk_tokens=8000,
            oversized_line_strategy="placeholder",
            oversized_line_context_chars=250,
        )
        
        _create_successful_pr_item(sample_pr_data, raw_data_config=config)
        
        # Verify chunker was called with correct config
        assert mock_get_chunker.called
        # The config should have the oversized line settings
        call_args = mock_get_chunker.call_args
        if call_args.kwargs.get('config'):
            chunker_config = call_args.kwargs['config']
            from qm_app.services.qa_service.qa_defects_service.utils.pr_data_chunker import OversizedLineStrategy
            assert chunker_config.oversized_line_strategy == OversizedLineStrategy.PLACEHOLDER
            assert chunker_config.oversized_line_context_chars == 250
```

### 5.4 Debug Playground

**File**: `qm_app/services/qa_service/qa_defects_service/tests/debug_playground_pr_raw_data.py`

```python
"""
Debug Playground - PR Raw Data and Chunking (with Oversized Line Handling)

Manual testing entry point for PR raw data features.
Run with: python -m qm_app.services.qa_service.qa_defects_service.tests.debug_playground_pr_raw_data

Tests:
1. Fetch and use GitHubPRData.to_text() (no separate raw data model)
2. Chunking with oversized line handling
3. Downstream consumption patterns
"""

import asyncio
from pprint import pprint

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    FileChangeData,
    CommitActivityData,
)
from qm_app.services.qa_service.qa_defects_service.utils.pr_data_chunker import (
    PRDataChunker,
    ChunkingConfig,
    OversizedLineStrategy,
)
from qm_app.services.llm.llm_service import get_llm_service


async def test_fetch_and_to_text():
    """Test fetching PR and using enhanced to_text() method."""
    print("\n=== Test: Fetch and to_text() ===\n")
    
    pr_url = "https://github.com/mstr-kiai/web-dossier/pull/100"  # Replace with real PR
    
    service = GitHubPRService()
    pr_data_list = await service.fetch_multiple_prs_async([pr_url], cache_enabled=False)
    
    if not pr_data_list or not pr_data_list[0].success:
        print(f"Failed to fetch PR: {pr_data_list[0].error_message if pr_data_list else 'No data'}")
        return
    
    pr_data = pr_data_list[0]
    print(f"Fetched PR: {pr_data.pr_title}")
    print(f"Files: {pr_data.file_count}, Commits: {len(pr_data.commits or [])}")
    
    # Use enhanced to_text() directly on GitHubPRData (NO GitHubPRRawData conversion)
    llm_service = get_llm_service()
    full_text = pr_data.to_text()  # NEW: Direct method on existing model
    token_count = llm_service.count_tokens(full_text)
    print(f"Token count: {token_count}")
    
    # Print summary using enhanced to_summary_text()
    print("\n--- Summary ---")
    print(pr_data.to_summary_text()[:500] + "...")


async def test_chunking_with_oversized_lines():
    """Test chunking with oversized line handling (minified code)."""
    print("\n=== Test: Chunking with Oversized Lines ===\n")
    
    # Create PR data with minified JS (simulating real-world scenario)
    minified_js = "var a=function(){" + "x" * 5000 + "};"  # Single huge line
    
    pr_data = GitHubPRData(
        success=True,
        pr_url="https://github.com/org/repo/pull/999",
        pr_title="Build with minified assets",
        pr_body="This PR includes minified JS bundles.",
        author="developer",
        state="open",
        file_count=3,
        additions=5000,
        deletions=0,
        file_details=[
            FileChangeData(
                filename="dist/bundle.min.js",
                status="added",
                additions=5000,
                patch=f"+{minified_js}",  # Single oversized line
            ),
            FileChangeData(
                filename="src/app.py",
                status="modified",
                additions=50,
                deletions=10,
                patch="@@ -1,10 +1,50 @@\n+import logging\n" + "\n+# Normal code\n" * 40,
            ),
        ],
    )
    
    # Test all three strategies
    strategies = [
        OversizedLineStrategy.TRUNCATE,
        OversizedLineStrategy.PLACEHOLDER,
        OversizedLineStrategy.FORCE_SPLIT,
    ]
    
    for strategy in strategies:
        print(f"\n--- Strategy: {strategy.value} ---")
        
        config = ChunkingConfig(
            max_chunk_tokens=2000,
            oversized_line_strategy=strategy,
            oversized_line_context_chars=100,
        )
        chunker = PRDataChunker(config=config)
        
        chunks, total_tokens = chunker.chunk(pr_data)
        
        print(f"Total tokens: {total_tokens}")
        print(f"Number of chunks: {len(chunks)}")
        
        for i, chunk in enumerate(chunks):
            chunk_tokens = chunker.count_tokens(chunk)
            print(f"  Chunk {i + 1}: {chunk_tokens} tokens")
            # Show first 200 chars
            preview = chunk[:200].replace('\n', '\\n')
            print(f"    Preview: {preview}...")


async def test_normal_chunking():
    """Test chunking with normal (non-minified) content."""
    print("\n=== Test: Normal Chunking ===\n")
    
    # Create PR data with normal code
    pr_data = GitHubPRData(
        success=True,
        pr_url="https://github.com/org/repo/pull/123",
        pr_title="Large refactoring PR",
        pr_body="This PR refactors the entire codebase..." + " description " * 100,
        author="developer",
        state="open",
        file_count=50,
        file_details=[
            FileChangeData(
                filename=f"src/module{i}/file{j}.py",
                status="modified",
                additions=100,
                deletions=50,
                patch="@@ -1,50 +1,100 @@\n" + "\n+# Line of code\n" * 50,
            )
            for i in range(5)
            for j in range(2)
        ],
        commits=[
            CommitActivityData(
                sha=f"abc{i}1234",
                message=f"Commit {i}: Refactor module {i}",
                date="2026-01-24T10:00:00Z",
                repo="org/repo",
                files_changed=2,
            )
            for i in range(5)
        ],
    )
    
    config = ChunkingConfig(
        max_chunk_tokens=4000,
        overlap_tokens=100,
    )
    chunker = PRDataChunker(config=config)
    
    chunks, total_tokens = chunker.chunk(pr_data)
    
    print(f"Total tokens: {total_tokens}")
    print(f"Number of chunks: {len(chunks)}")
    
    for i, chunk in enumerate(chunks):
        chunk_tokens = chunker.count_tokens(chunk)
        print(f"  Chunk {i + 1}: {chunk_tokens} tokens, {len(chunk)} chars")


async def test_downstream_consumption():
    """Test downstream LLM consumption pattern."""
    print("\n=== Test: Downstream Consumption ===\n")
    
    llm_service = get_llm_service()
    
    # Create sample PR data
    pr_data = GitHubPRData(
        success=True,
        pr_url="https://github.com/org/repo/pull/123",
        pr_title="Add user authentication",
        pr_body="This PR implements OAuth2 authentication flow.",
        author="developer",
        state="merged",
        additions=500,
        deletions=50,
        file_count=10,
    )
    
    # Use enhanced to_text() directly
    full_text = pr_data.to_text()
    token_count = llm_service.count_tokens(full_text)
    
    print(f"Full text tokens: {token_count}")
    
    max_context = 8000
    if token_count <= max_context:
        print(f"Content fits in context ({token_count} <= {max_context})")
        content = full_text
    else:
        print(f"Content exceeds context, using summary")
        content = pr_data.to_summary_text()
    
    print(f"\nContent preview:\n{content[:500]}...")


async def main():
    """Run all debug tests."""
    print("=" * 60)
    print("PR Raw Data and Chunking - Debug Playground")
    print("=" * 60)
    print("NOTE: Uses GitHubPRData.to_text() directly (no GitHubPRRawData)")
    print("=" * 60)
    
    await test_fetch_and_to_text()
    await test_chunking_with_oversized_lines()
    await test_normal_chunking()
    await test_downstream_consumption()
    
    print("\n" + "=" * 60)
    print("Debug tests completed")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 6. Implementation Checklist

> **UPDATED**: Reflects review feedback + functional programming refactoring (pure functions, 10-20 lines each).

- [ ] **Phase 1: Enhance Existing Models** (2-3 hours)
  - [ ] Add `to_text(include_patch)` method to `FileChangeData` in `github_service/models/models.py`
  - [ ] Add `to_text(include_file_details)` method to `CommitActivityData` in `github_service/models/models.py`
  - [ ] Add `to_text(include_patches, include_commits)` method to `GitHubPRData` in `github_service/models/models.py`
  - [ ] Add `to_summary_text()` method to `GitHubPRData`
  - [ ] Update `GitHubPRItem` with `pr_data` reference field (replaces `raw_data`)
  - [ ] Write unit tests for enhanced `to_text()` methods

- [ ] **Phase 2: Chunker Utility with Functional Decomposition** (5-6 hours)
  - [ ] Create `pr_data_chunker.py` in utils/
  - [ ] Implement `OversizedLineStrategy` enum (TRUNCATE, FORCE_SPLIT, PLACEHOLDER)
  - [ ] Implement `ChunkingConfig` with oversized line settings
  - [ ] **Pure Functions for Chunking (10-20 lines each)**:
    - [ ] `_create_continuation_header()` - Creates chunk continuation headers
    - [ ] `_process_single_file()` - Processes one file, returns fit/overflow decision
    - [ ] `_chunk_files_into_groups()` - Groups files into appropriately-sized chunks
    - [ ] `_chunk_single_commit()` - Processes one commit for chunking
    - [ ] `_chunk_commits_into_groups()` - Groups commits into chunks
    - [ ] `_build_hierarchical_chunks()` - Orchestrator for hierarchical chunking
  - [ ] **Pure Functions for File Splitting (10-20 lines each)**:
    - [ ] `_create_file_metadata_placeholder()` - Placeholder for files without patch
    - [ ] `_create_file_chunk_header()` - Creates file chunk header
    - [ ] `_create_patch_continuation_header()` - Continuation header for split patches
    - [ ] `_process_patch_line()` - Processes single patch line
    - [ ] `_split_large_file()` - Orchestrator for file splitting
  - [ ] **Pure Strategy Functions for Oversized Lines (10-15 lines each)**:
    - [ ] `_apply_placeholder_strategy()` - Returns placeholder string
    - [ ] `_apply_truncate_strategy()` - Truncates with context preservation
    - [ ] `_apply_force_split_strategy()` - Splits into multiple chunks
    - [ ] `_handle_oversized_line()` - Dispatcher to strategy functions
  - [ ] Write unit tests for each pure function independently

- [ ] **Phase 3: Configuration** (1-2 hours)
  - [ ] Add `QADefectsRawDataConfig` to config models with oversized line settings
  - [ ] Update `qa_defects_service.yaml` with new config section
  - [ ] Add `get_oversized_strategy_enum()` helper method
  - [ ] Write tests for config loading

- [ ] **Phase 4: Tool Integration with Functional Decomposition** (2-3 hours)
  - [ ] **Pure Helper Functions for PR Item Creation (10-20 lines each)**:
    - [ ] `_build_base_pr_item()` - Builds core GitHubPRItem
    - [ ] `_compute_raw_data_token_count()` - Pure token counting
    - [ ] `_build_chunking_config()` - Builds ChunkingConfig from raw data config
    - [ ] `_apply_raw_data_enhancements()` - Applies pr_data, tokens, chunks
    - [ ] `_create_successful_pr_item()` - Orchestrator function
  - [ ] Remove any references to `GitHubPRRawData` (use `GitHubPRData` directly)
  - [ ] Write unit tests for each helper function

- [ ] **Phase 5: Documentation** (1-2 hours)
  - [ ] Update `qm_app/services/qa_service/qa_defects_service/tools/README.md` with the new usage and test instructions (this is the main documentation for the tool)
  - [ ] Add usage examples to tool docstrings
  - [ ] Create debug playground with oversized line tests

- [ ] **Phase 6: Downstream Patterns** (2-3 hours) [Optional]
  - [ ] Document chunked analysis pattern with placeholder handling
  - [ ] Add `get_best_pr_content()` utility
  - [ ] Update agent prompts to handle `[Content too long]` placeholders

**Total Estimated Effort**: 14-20 hours

---

## 7. Success Criteria

1. **Data Preservation**: PR data accessible via `GitHubPRData.to_text()` (no separate model)
2. **Token Awareness**: Token counts computed and cached efficiently
3. **Chunking Reliability**: Large PRs chunked without data loss
4. **Oversized Line Handling**: Minified JS/CSS handled without violating token limits (**CRITICAL**)
5. **Memory Efficiency**: No data duplication (single `GitHubPRData` reference)
6. **Backward Compatibility**: Existing code works unchanged when `include_pr_data=False`
7. **Test Coverage**: ≥95% coverage for new code, including oversized line edge cases
8. **Performance**: No significant latency increase for typical PR fetches
9. **Functional Style Adherence**: All functions follow pure function pattern (10-20 lines, no mutation, testable independently)

---

## 8. Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| ~~Memory usage increase~~ | ~~High~~ | **RESOLVED**: No duplicate model; store reference to `GitHubPRData` |
| **Oversized single lines** | **MODERATE** | **FIXED**: `_handle_oversized_line()` with configurable strategy |
| Token count caching overhead | Medium | Use efficient cache keys, TTL |
| Chunking quality | Medium | Test with various PR sizes, iterate on strategy |
| Breaking existing consumers | High | Feature flag, gradual rollout |
| Force-split corrupting code | Low | Default to TRUNCATE; FORCE_SPLIT only if explicitly configured |

---

## 9. Functional Programming Decomposition

> **Design Principle**: All large functions are decomposed into smaller pure functions (10-20 lines each) that are independently testable, avoid mutation, and follow single responsibility principle.

### 9.1 PRDataChunker Decomposition

The `PRDataChunker` class uses the following decomposition pattern:

```
PRDataChunker
├── chunk()  # Main entry point
│   └── _build_hierarchical_chunks()  # Orchestrator
│       ├── _create_continuation_header()    # Pure: header creation
│       ├── _chunk_files_into_groups()       # Pure: file grouping
│       │   └── _process_single_file()       # Pure: single file processing
│       └── _chunk_commits_into_groups()     # Pure: commit grouping
│           └── _chunk_single_commit()       # Pure: single commit processing
│
├── _split_large_file()  # Orchestrator for file splitting
│   ├── _create_file_metadata_placeholder()  # Pure: placeholder creation
│   ├── _create_file_chunk_header()          # Pure: header creation
│   ├── _create_patch_continuation_header()  # Pure: continuation header
│   └── _process_patch_line()                # Pure: line processing
│
└── _handle_oversized_line()  # Dispatcher
    ├── _apply_placeholder_strategy()  # Pure: placeholder strategy
    ├── _apply_truncate_strategy()     # Pure: truncate strategy
    └── _apply_force_split_strategy()  # Pure: force-split strategy
```

### 9.2 PR Item Creation Decomposition

```
_create_successful_pr_item()  # Orchestrator
├── _build_base_pr_item()               # Pure: base item construction
├── _compute_raw_data_token_count()     # Pure: token counting
├── _build_chunking_config()            # Pure: config construction
└── _apply_raw_data_enhancements()      # Applies enhancements
```

### 9.3 Benefits of This Approach

| Benefit | Description |
|---------|-------------|
| **Testability** | Each function can be unit tested independently |
| **Readability** | Small functions are easier to understand |
| **Maintainability** | Changes are localized to specific functions |
| **Reusability** | Pure functions can be reused in different contexts |
| **Debugging** | Issues can be traced to specific small functions |

---

## 10. Changelog

| Date | Change | Author |
|------|--------|--------|
| 2026-01-24 | Initial TDD plan created | TDD Architect |
| 2026-01-24 | **Post-review update**: Removed `GitHubPRRawData`, enhanced `GitHubPRData` instead | TDD Architect |
| 2026-01-24 | **Post-review update**: Added `_handle_oversized_line()` with configurable strategies | TDD Architect |
| 2026-01-24 | **Post-review update**: Added `OversizedLineStrategy` enum (TRUNCATE, FORCE_SPLIT, PLACEHOLDER) | TDD Architect |
| 2026-01-24 | **Functional refactoring**: Decomposed massive functions into 10-20 line pure functions | TDD Architect |

---

## Appendix A: Token Budget Guidelines

| PR Size | Typical Token Count | Recommended Handling |
|---------|---------------------|---------------------|
| Small (<5 files) | 500-2000 | Single chunk |
| Medium (5-20 files) | 2000-8000 | Single chunk or 2 chunks |
| Large (20-50 files) | 8000-20000 | 2-4 chunks |
| Very Large (50+ files) | 20000+ | 5+ chunks, consider summary only |
| **With Minified Assets** | Variable | Use TRUNCATE or PLACEHOLDER strategy |

## Appendix B: Sample Output

### Single Chunk Example

```json
{
  "pr_url": "https://github.com/org/repo/pull/123",
  "title": "Add authentication",
  "raw_data_token_count": 3500,
  "raw_data_chunks": [],
  "pr_data": "<reference to GitHubPRData object>"
}
```

### Chunked Example

```json
{
  "pr_url": "https://github.com/org/repo/pull/456",
  "title": "Major refactoring",
  "raw_data_token_count": 25000,
  "raw_data_chunk_token_limit": 8000,
  "raw_data_chunks": [
    "# Pull Request: Major refactoring\n...(chunk 1)...",
    "[Continued from ...]\n...(chunk 2)...",
    "[Continued from ...]\n...(chunk 3)...",
    "[Continued from ...]\n...(chunk 4)..."
  ],
  "pr_data": "<reference to GitHubPRData object>"
}
```

### Oversized Line Handling Examples

#### TRUNCATE Strategy (Default)
```
File: dist/bundle.min.js (added)
Changes: +5000/-0
Patch:
var a=function(){xxxxxxxx...
[...truncated 12500 tokens (50000 chars)...]
...}};module.exports=a;
```

#### PLACEHOLDER Strategy
```
File: dist/bundle.min.js (added)
Changes: +5000/-0
Patch:
[Content too long: 12500 tokens - likely minified code in dist/bundle.min.js]
```

#### FORCE_SPLIT Strategy
```
Chunk 1:
[dist/bundle.min.js - oversized line part 1]
var a=function(){xxxxxxxx...

Chunk 2:
[dist/bundle.min.js - oversized line part 2]
...continued content...

Chunk 3:
[dist/bundle.min.js - oversized line part 3]
...}};module.exports=a;
```

## Appendix C: Review Feedback Summary

### Applied Suggestions

| Severity | Issue | Resolution |
|----------|-------|------------|
| **MODERATE** | Single line exceeding `max_chunk_tokens` | Added `_handle_oversized_line()` with configurable strategies |
| **POLISH** | Data duplication (`GitHubPRRawData` mirrors `GitHubPRData`) | Removed `GitHubPRRawData`; enhanced `GitHubPRData` with `to_text()` methods |
| **POLISH** | Token counting overhead | Verified: `tiktoken` is local, O(N) with low constant factor |

### Key Design Changes from Review

1. **No `GitHubPRRawData`**: Store `pr_data` reference directly to avoid memory duplication
2. **Oversized Line Strategies**: Three configurable options (TRUNCATE, FORCE_SPLIT, PLACEHOLDER)
3. **Enhanced Existing Models**: Added `to_text()` methods to `FileChangeData`, `CommitActivityData`, `GitHubPRData`
