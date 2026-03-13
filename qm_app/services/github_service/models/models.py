"""
GitHub Service Data Models

Immutable dataclasses for representing GitHub Pull Request data and approval results.
Following functional programming principles with type safety and JSON serialization.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
import fnmatch


@dataclass(frozen=True)
class FileChangeData:
    """
    Immutable data model for individual file changes within a commit or PR.

    Stores both raw patch data and a preview suitable for LLM context.

    Attributes:
        filename: File path relative to repository root
        status: Change type - "added", "removed", "modified", "renamed"
        additions: Number of lines added
        deletions: Number of lines removed
        patch: Full raw patch/diff content (optional, can be large)
        patch_preview: Truncated patch for LLM context (first N lines)
        previous_filename: Original filename if renamed

    Usage:
        >>> file_change = FileChangeData(
        ...     filename="src/services/api.py",
        ...     status="modified",
        ...     additions=25,
        ...     deletions=10,
        ...     patch="@@ -1,5 +1,7 @@\\n+import logging\\n...",
        ...     patch_preview="@@ -1,5 +1,7 @@\\n+import logging\\n..."
        ... )
        >>> file_change.to_llm_summary()
        "- src/services/api.py (modified): +25/-10"
    """
    filename: str
    status: str  # "added", "removed", "modified", "renamed"
    additions: int = 0
    deletions: int = 0
    patch: Optional[str] = None  # Full raw patch (for storage/reference)
    patch_preview: Optional[str] = None  # Truncated patch (for LLM)
    previous_filename: Optional[str] = None  # For renames

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result: Dict[str, Any] = {
            'filename': self.filename,
            'status': self.status,
            'additions': self.additions,
            'deletions': self.deletions
        }
        if self.patch:
            result['patch'] = self.patch
        if self.patch_preview:
            result['patch_preview'] = self.patch_preview
        if self.previous_filename:
            result['previous_filename'] = self.previous_filename
        return result

    def to_llm_summary(self, include_preview: bool = True) -> str:
        """
        Generate a compact summary suitable for LLM context.

        Args:
            include_preview: Whether to include patch preview lines

        Returns:
            Formatted string like:
            "- src/api.py (modified): +25/-10
               Preview:
               @@ -1,5 +1,7 @@
               +import logging"
        """
        lines = [f"- {self.filename} ({self.status}): +{self.additions}/-{self.deletions}"]
        if include_preview and self.patch_preview:
            preview_lines = self.patch_preview.split('\n')[:5]  # First 5 lines
            lines.append("  Preview:\n  " + "\n  ".join(preview_lines))
        return "\n".join(lines)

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

    @classmethod
    def from_github_file(
        cls,
        github_file,  # PyGithub File object
        max_preview_lines: int = 20
    ) -> 'FileChangeData':
        """
        Factory method to create FileChangeData from PyGithub File object.

        Args:
            github_file: PyGithub File object from PR/commit
            max_preview_lines: Max lines to include in patch_preview

        Returns:
            FileChangeData instance
        """
        patch = getattr(github_file, 'patch', None)
        patch_preview = None
        if patch:
            lines = patch.split('\n')[:max_preview_lines]
            patch_preview = '\n'.join(lines)

        return cls(
            filename=github_file.filename,
            status=github_file.status,
            additions=github_file.additions,
            deletions=github_file.deletions,
            patch=patch,
            patch_preview=patch_preview,
            previous_filename=getattr(github_file, 'previous_filename', None)
        )


@dataclass(frozen=True)
class FileChangesFetchConfig:
    """
    Configuration for fetching file changes.

    Controls what data is fetched and how it's processed for LLM.

    Supports two-tier exclusion mechanism:
    1. **Metadata-only exclusion** (skip_details_patterns): Files matching these patterns
       are included in the file list for counting/stats but WITHOUT fetching patch content.
    2. **Full exclusion** (exclude_patterns): Files matching these patterns are completely
       excluded from results.

    Attributes:
        fetch_file_changes: Whether to fetch file change details at all
        include_patch: Whether to store full patch content
        max_preview_lines: Max lines per file for patch_preview
        max_files_per_item: Max files to fetch per commit/PR (safety limit)
        max_commits_per_pr: Max commits to fetch per PR (safety limit)
        max_patch_size_bytes: Max patch size in bytes to include (skip large patches)
        priority_extensions: File extensions to prioritize for LLM summary
        exclude_patterns: Glob patterns for files to completely exclude
        skip_details_patterns: Glob patterns for files to include metadata only (no patch)
        exclude_authors: Author usernames to exclude (case-insensitive)
        max_llm_tokens_per_item: Token budget for LLM summary generation
    """
    fetch_file_changes: bool = False  # Opt-in to avoid N+1 by default
    include_patch: bool = True
    max_preview_lines: int = 20
    max_files_per_item: int = 50  # Safety limit
    max_commits_per_pr: int = 50  # Safety limit: Cap commits fetched per PR
    max_patch_size_bytes: int = 50000  # Safety limit: Skip large patches
    priority_extensions: tuple = ('.py', '.ts', '.tsx', '.js', '.jsx', '.java', '.go')
    exclude_patterns: tuple = (
        '*.lock',
        'package-lock.json',
        'yarn.lock',
        '*.min.js',
        '*.min.css',
        '*.map'
    )
    # Patterns for files to include but skip detailed patch fetching
    # Files matching these are still counted and show +/-lines but without patch content
    skip_details_patterns: tuple = ("*.md", "*.txt", "*.yaml")  # Default: skip details for docs/config files
    exclude_authors: tuple = ()  # Author usernames to exclude (case-insensitive)
    max_llm_tokens_per_item: int = 2000  # Token budget for LLM summaries

    def should_include_file(self, filename: str) -> bool:
        """
        Determine if a file should be included based on exclude patterns.

        Args:
            filename: Filename to check

        Returns:
            True if file should be included
        """
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(filename, pattern):
                return False
        return True

    def should_skip_file_details(self, filename: str) -> bool:
        """
        Determine if file details (patch) should be skipped.

        Returns True if file matches any skip_details_patterns.
        Files matching this are still included in results but without patch content.

        Args:
            filename: Filename to check (can include path)

        Returns:
            True if patch should be skipped, False otherwise
        """
        if not filename:
            return False
        for pattern in self.skip_details_patterns:
            if fnmatch.fnmatch(filename, pattern):
                return True
        return False

    def get_file_inclusion_mode(self, filename: str) -> str:
        """
        Get inclusion mode for a file.

        Encapsulates the two-tier filtering logic into a single method
        for cleaner control flow in the service.

        Precedence: exclude_patterns > skip_details_patterns > full inclusion

        Args:
            filename: Filename to check

        Returns:
            'exclude' - File should be completely excluded
            'metadata_only' - Include file but skip patch content
            'full' - Include file with full patch content
        """
        if not self.should_include_file(filename):
            return 'exclude'
        if self.should_skip_file_details(filename):
            return 'metadata_only'
        return 'full'

    def get_file_priority(self, filename: str) -> int:
        """
        Get priority score for a file (higher = more important for LLM).

        Args:
            filename: Filename to score

        Returns:
            Priority score (0-100)
        """
        ext = '.' + filename.split('.')[-1] if '.' in filename else ''
        if ext in self.priority_extensions:
            return 100
        if ext in ('.md', '.txt', '.yaml', '.yml', '.json'):
            return 50
        return 10

    def should_include_author(self, author: str) -> bool:
        """
        Determine if an author should be included based on exclude_authors list.

        Case-insensitive matching is used to handle variations in author names.

        Args:
            author: Author username to check

        Returns:
            True if author should be included, False if excluded
        """
        if not author or not self.exclude_authors:
            return True
        author_lower = author.lower()
        return not any(
            excluded.lower() == author_lower
            for excluded in self.exclude_authors
        )


@dataclass(frozen=True)
class ActivityFetchRequest:
    """
    Immutable request parameters for fetching GitHub activity.

    Groups common parameters used by fetch_user_commits_async,
    fetch_user_prs_async, and fetch_user_activity_async.

    Attributes:
        github_user: GitHub username to fetch activity for
        repos: List of repository names to query (in 'org/repo' format)
        start_time: Start of time range (timezone-aware recommended)
        end_time: End of time range (timezone-aware recommended)
        cache_enabled: Whether to use caching (default: True)
        file_changes_config: Optional config for fetching file changes (default: None)

    Usage:
        >>> from zoneinfo import ZoneInfo
        >>> request = ActivityFetchRequest(
        ...     github_user='xuyin_mstr',
        ...     repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
        ...     start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
        ...     end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
        ... )
        >>> activity = await pr_service.fetch_user_activity_async(request)
    """
    github_user: str
    repos: tuple  # Tuple[str, ...] - immutable list of repos
    start_time: datetime
    end_time: datetime
    cache_enabled: bool = True
    file_changes_config: Optional['FileChangesFetchConfig'] = None

    def __post_init__(self):
        """Validate request parameters."""
        # Frozen dataclass workaround: use object.__setattr__ for validation
        if self.end_time < self.start_time:
            raise ValueError(
                f"end_time ({self.end_time.isoformat()}) must be >= "
                f"start_time ({self.start_time.isoformat()})"
            )
        if not self.repos:
            raise ValueError("'repos' must be a non-empty list")

    @property
    def should_fetch_file_changes(self) -> bool:
        """Check if file changes should be fetched."""
        config = self.file_changes_config
        return config is not None and config.fetch_file_changes

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/serialization."""
        result: Dict[str, Any] = {
            'github_user': self.github_user,
            'repos': list(self.repos),
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'cache_enabled': self.cache_enabled
        }
        if self.file_changes_config:
            result['file_changes_config'] = {
                'fetch_file_changes': self.file_changes_config.fetch_file_changes,
                'max_files_per_item': self.file_changes_config.max_files_per_item,
                'max_preview_lines': self.file_changes_config.max_preview_lines
            }
        return result

    @classmethod
    def from_params(
        cls,
        github_user: str,
        repos: List[str],
        start_time: datetime,
        end_time: datetime,
        cache_enabled: bool = True,
        file_changes_config: Optional['FileChangesFetchConfig'] = None
    ) -> 'ActivityFetchRequest':
        """
        Factory method to create ActivityFetchRequest from parameters.

        Converts mutable repos list to immutable tuple.

        Args:
            github_user: GitHub username
            repos: List of repository names
            start_time: Start of time range
            end_time: End of time range
            cache_enabled: Whether to use caching
            file_changes_config: Optional config for fetching file changes

        Returns:
            ActivityFetchRequest instance
        """
        return cls(
            github_user=github_user,
            repos=tuple(repos),
            start_time=start_time,
            end_time=end_time,
            cache_enabled=cache_enabled,
            file_changes_config=file_changes_config
        )


@dataclass
class PRData:
    """Immutable data model for Pull Request information."""
    title: str
    user: str
    state: str
    labels: List[dict] = field(default_factory=list)
    changed_files: int = 0
    mergeable_state: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def has_label(self, label_name: str) -> bool:
        """Check if PR has a specific label."""
        return any(label.get('name') == label_name for label in self.labels)

    def get_label_names(self) -> List[str]:
        """Get list of label names."""
        return [label.get('name', '') for label in self.labels]


@dataclass
class GitHubPRData:
    """
    Comprehensive data model for GitHub Pull Request information.
    Used by GitHubPRService to return structured PR data.

    Enhanced with detailed file changes and commit history for LLM context.

    Attributes:
        success: Whether PR data was fetched successfully
        pr_url: Original PR URL
        pr_title: PR title
        pr_body: PR description/body
        author: PR author username
        state: PR state ('open', 'closed', 'merged')
        excluded: True if PR was excluded (e.g., author in exclude list)
        file_details: Structured file changes with patches
        commits: Commit history for the PR
    """
    success: bool
    pr_url: str
    pr_title: Optional[str] = None
    pr_body: Optional[str] = None
    pr_files: Optional[List] = None
    file_count: int = 0
    additions: int = 0
    deletions: int = 0
    pr_context: Optional[str] = None  # Formatted context for LLM
    owner: Optional[str] = None
    repo: Optional[str] = None
    pr_number: Optional[str] = None
    error_message: Optional[str] = None
    # Enhanced fields for detailed PR data (Section 1 of refactor plan)
    author: Optional[str] = None  # PR author username
    state: Optional[str] = None  # PR state ('open', 'closed', 'merged')
    excluded: bool = False  # True if PR was excluded (e.g., author in exclude list)
    file_details: Optional[List['FileChangeData']] = None  # Structured file changes with patches
    commits: Optional[List['CommitActivityData']] = None  # Commit history for the PR
    fetched_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            'success': self.success,
            'pr_url': self.pr_url,
        }

        if self.pr_title:
            result['pr_title'] = self.pr_title
        if self.pr_body:
            result['pr_body'] = self.pr_body
        if self.file_count:
            result['file_count'] = self.file_count
        if self.additions:
            result['additions'] = self.additions
        if self.deletions:
            result['deletions'] = self.deletions
        if self.pr_context:
            result['pr_context'] = self.pr_context
        if self.owner:
            result['owner'] = self.owner
        if self.repo:
            result['repo'] = self.repo
        if self.pr_number:
            result['pr_number'] = self.pr_number
        if self.error_message:
            result['error_message'] = self.error_message
        # Include enhanced fields when present
        if self.author:
            result['author'] = self.author
        if self.state:
            result['state'] = self.state
        if self.excluded:
            result['excluded'] = self.excluded
        if self.file_details:
            result['file_details'] = [fd.to_dict() for fd in self.file_details]
        if self.commits:
            result['commits'] = [c.to_dict() for c in self.commits]

        return result

    def is_valid(self) -> bool:
        """Check if PR data was successfully fetched."""
        return self.success and self.pr_title is not None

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


@dataclass
class ApprovalResult:
    """Immutable data model for approval operation results."""
    success: bool
    repo: str
    pr_number: int
    message: str
    pr_title: Optional[str] = None
    pr_author: Optional[str] = None
    review_id: Optional[int] = None
    review_url: Optional[str] = None
    error: Optional[str] = None
    skipped: bool = False
    reason: Optional[str] = None
    already_approved: bool = False
    pr_data: Optional[PRData] = None
    processed_at: datetime = field(default_factory=datetime.now)

    def is_approved(self) -> bool:
        """Check if PR was successfully approved."""
        return self.success and not self.skipped and not self.already_approved

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            'success': self.success,
            'repo': self.repo,
            'pr_number': self.pr_number,
            'message': self.message,
        }

        if self.pr_title:
            result['pr_title'] = self.pr_title
        if self.pr_author:
            result['pr_author'] = self.pr_author
        if self.review_id:
            result['review_id'] = self.review_id
        if self.review_url:
            result['review_url'] = self.review_url
        if self.error:
            result['error'] = self.error
        if self.skipped:
            result['skipped'] = self.skipped
        if self.reason:
            result['reason'] = self.reason
        if self.already_approved:
            result['already_approved'] = self.already_approved
        if self.pr_data:
            result['pr_data'] = {
                'title': self.pr_data.title,
                'user': self.pr_data.user,
                'state': self.pr_data.state,
                'labels': self.pr_data.labels,
                'changed_files': self.pr_data.changed_files,
                'mergeable_state': self.pr_data.mergeable_state,
            }

        return result


@dataclass(frozen=True)
class GitHubPRContentSummary:
    """
    Immutable result of GitHub PR LLM summarization.

    Contains LLM-generated summary of PR content including key changes
    and impact analysis.
    """
    url: str
    title: Optional[str] = None
    summary: Optional[str] = None
    key_changes: tuple = field(default_factory=tuple)  # Immutable list
    impact_areas: tuple = field(default_factory=tuple)  # Immutable list
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    success: bool = False
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result: Dict[str, Any] = {
            'url': self.url,
            'success': self.success,
        }

        if self.title:
            result['title'] = self.title
        if self.summary:
            result['summary'] = self.summary
        if self.key_changes:
            result['key_changes'] = list(self.key_changes)
        if self.impact_areas:
            result['impact_areas'] = list(self.impact_areas)
        if self.files_changed:
            result['files_changed'] = self.files_changed
        if self.additions:
            result['additions'] = self.additions
        if self.deletions:
            result['deletions'] = self.deletions
        if self.error_message:
            result['error_message'] = self.error_message

        return result

    @classmethod
    def from_pr_data_and_llm_response(
        cls,
        pr_data: 'GitHubPRData',
        llm_response: Dict[str, Any]
    ) -> 'GitHubPRContentSummary':
        """
        Factory method to create GitHubPRContentSummary from PR data and LLM response.

        Args:
            pr_data: GitHubPRData object with PR information
            llm_response: Dictionary with LLM-generated summary

        Returns:
            GitHubPRContentSummary instance
        """
        return cls(
            url=pr_data.pr_url,
            title=pr_data.pr_title,
            summary=llm_response.get('summary'),
            key_changes=tuple(llm_response.get('key_changes', [])),
            impact_areas=tuple(llm_response.get('impact_areas', [])),
            files_changed=pr_data.file_count,
            additions=pr_data.additions,
            deletions=pr_data.deletions,
            success=True
        )

    @classmethod
    def from_error(cls, url: str, error_message: str) -> 'GitHubPRContentSummary':
        """
        Factory method to create error result.

        Args:
            url: PR URL that failed
            error_message: Error description

        Returns:
            GitHubPRContentSummary with error state
        """
        return cls(
            url=url,
            success=False,
            error_message=error_message
        )


@dataclass(frozen=True)
class CommitActivityData:
    """
    Immutable data model for commit activity information.

    Used by GitHubPRService.fetch_user_commits_async() to return structured commit data.
    Enhanced with file changes support.
    """
    sha: str  # First 7 characters of commit hash
    message: str  # First line of commit message
    date: str  # ISO format datetime string
    repo: str  # Repository name (e.g., "mstr-kiai/web-dossier")
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    # NEW: File change details
    file_changes: tuple = field(default_factory=tuple)  # Tuple[FileChangeData, ...]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result: Dict[str, Any] = {
            'sha': self.sha,
            'message': self.message,
            'date': self.date,
            'repo': self.repo,
            'files_changed': self.files_changed,
            'additions': self.additions,
            'deletions': self.deletions
        }
        if self.file_changes:
            result['file_changes'] = [fc.to_dict() for fc in self.file_changes]
        return result

    def get_llm_summary(self, max_tokens: int = 2000) -> str:
        """
        Generate LLM-friendly summary with token budget.

        Prioritizes code files over config/lock files.

        Args:
            max_tokens: Approximate token budget (1 token ≈ 4 chars)

        Returns:
            Formatted summary string within token budget
        """
        max_chars = max_tokens * 4  # Approximate chars per token

        lines = [f"Commit {self.sha}: {self.message}"]
        lines.append(f"Files: {self.files_changed}, +{self.additions}/-{self.deletions}")

        current_length = sum(len(line) for line in lines) + len(lines)

        if self.file_changes:
            # Sort by priority (code files first)
            sorted_files = sorted(
                self.file_changes,
                key=lambda f: (
                    0 if any(f.filename.endswith(ext) for ext in ('.py', '.ts', '.tsx', '.js')) else 1,
                    -f.additions - f.deletions  # Then by change size
                )
            )

            files_added = 0
            for fc in sorted_files:
                file_summary = fc.to_llm_summary(include_preview=True)
                if current_length + len(file_summary) < max_chars:
                    lines.append(file_summary)
                    current_length += len(file_summary)
                    files_added += 1
                else:
                    remaining = len(sorted_files) - files_added
                    if remaining > 0:
                        lines.append(f"... and {remaining} more files")
                    break

        return '\n'.join(lines)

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


@dataclass(frozen=True)
class PRActivityData:
    """
    Immutable data model for PR activity information.

    Used by GitHubPRService.fetch_user_prs_async() to return structured PR data.
    Different from GitHubPRData which is for detailed PR content fetching.

    Enhanced with file changes support.
    Note: merged_at is currently left as None to support efficient fetching of both Open and Closed PRs.
    """
    number: int  # PR number
    title: str  # PR title
    state: str  # "open", "closed", or "merged"
    created_at: str  # ISO format datetime string
    repo: str  # Repository name
    merged_at: Optional[str] = None  # ISO format or None if not merged
    # NEW: File change details
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    file_changes: tuple = field(default_factory=tuple)  # Tuple[FileChangeData, ...]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result: Dict[str, Any] = {
            'number': self.number,
            'title': self.title,
            'state': self.state,
            'created_at': self.created_at,
            'repo': self.repo,
            'files_changed': self.files_changed,
            'additions': self.additions,
            'deletions': self.deletions
        }
        if self.merged_at:
            result['merged_at'] = self.merged_at
        if self.file_changes:
            result['file_changes'] = [fc.to_dict() for fc in self.file_changes]
        return result

    def get_llm_summary(self, max_tokens: int = 2000) -> str:
        """
        Generate LLM-friendly summary with token budget.

        Args:
            max_tokens: Approximate token budget

        Returns:
            Formatted summary string within token budget
        """
        max_chars = max_tokens * 4  # Approximate chars per token

        lines = [f"PR #{self.number}: {self.title}"]
        lines.append(f"State: {self.state}, Files: {self.files_changed}, +{self.additions}/-{self.deletions}")

        current_length = sum(len(line) for line in lines) + len(lines)

        if self.file_changes:
            # Sort by priority (code files first)
            sorted_files = sorted(
                self.file_changes,
                key=lambda f: (
                    0 if any(f.filename.endswith(ext) for ext in ('.py', '.ts', '.tsx', '.js')) else 1,
                    -f.additions - f.deletions  # Then by change size
                )
            )

            files_added = 0
            for fc in sorted_files:
                file_summary = fc.to_llm_summary(include_preview=True)
                if current_length + len(file_summary) < max_chars:
                    lines.append(file_summary)
                    current_length += len(file_summary)
                    files_added += 1
                else:
                    remaining = len(sorted_files) - files_added
                    if remaining > 0:
                        lines.append(f"... and {remaining} more files")
                    break

        return '\n'.join(lines)


@dataclass(frozen=True)
class PRReviewActivityData:
    """
    Immutable data model for PR review activity information.

    Used by GitHubPRService.fetch_user_pr_reviews_async() to return structured
    review data. Tracks PRs where the user provided reviews (not authored).

    Note: This is planned for Phase 2 implementation.
    """
    pr_number: int  # PR number
    pr_title: str  # PR title
    repo: str  # Repository name
    review_state: str  # "APPROVED", "CHANGES_REQUESTED", "COMMENTED"
    submitted_at: str  # ISO format datetime string
    body: Optional[str] = None  # Review comment body (first 200 chars)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            'pr_number': self.pr_number,
            'pr_title': self.pr_title,
            'repo': self.repo,
            'review_state': self.review_state,
            'submitted_at': self.submitted_at
        }
        if self.body:
            result['body'] = self.body
        return result


@dataclass(frozen=True)
class UserActivityData:
    """
    Immutable data model for aggregated user activity across repositories.

    Used by GitHubPRService.fetch_user_activity_async() to return structured
    activity data containing commits and PRs from multiple repos.

    Note: PR reviews and issue activity are planned for Phase 2.
    """
    commits: tuple  # Tuple[CommitActivityData, ...] - immutable list of commits
    prs: tuple  # Tuple[PRActivityData, ...] - immutable list of PRs
    repos_with_activity: tuple  # Tuple[str, ...] - repos where user had activity
    # Phase 2 fields (not implemented yet):
    # pr_reviews: tuple = field(default_factory=tuple)  # Tuple[PRReviewActivityData, ...]
    # issue_comments: tuple = field(default_factory=tuple)  # Tuple[IssueCommentActivityData, ...]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'commits': [c.to_dict() for c in self.commits],
            'prs': [p.to_dict() for p in self.prs],
            'repos_with_activity': list(self.repos_with_activity)
        }

    @property
    def commit_count(self) -> int:
        """Total number of commits."""
        return len(self.commits)

    @property
    def pr_count(self) -> int:
        """Total number of PRs."""
        return len(self.prs)

    @property
    def has_activity(self) -> bool:
        """Check if user has any activity."""
        return len(self.commits) > 0 or len(self.prs) > 0

    @classmethod
    def from_lists(
        cls,
        commits: List['CommitActivityData'],
        prs: List['PRActivityData'],
        repos_with_activity: List[str]
    ) -> 'UserActivityData':
        """
        Factory method to create UserActivityData from mutable lists.

        Args:
            commits: List of CommitActivityData
            prs: List of PRActivityData
            repos_with_activity: List of repo names with activity

        Returns:
            Immutable UserActivityData instance
        """
        return cls(
            commits=tuple(commits),
            prs=tuple(prs),
            repos_with_activity=tuple(repos_with_activity)
        )
