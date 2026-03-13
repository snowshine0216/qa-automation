"""
PR Data Chunker - Intelligent chunking of GitHub PR data for LLM consumption.

Implements a hierarchical chunking strategy:
1. If total data fits within limit, return as single chunk
2. If not, chunk by logical sections (files, commits)
3. If individual sections are too large, chunk by content
4. **NEW**: If single lines exceed limit, truncate/force-split/placeholder

Uses LLMService for token counting with caching support.

NOTE: For new implementations, consider using `chunk_with_generic_chunker()`
which leverages the shared TextContentChunker for better code reuse.
"""


from typing import List, Optional, Tuple, TYPE_CHECKING
from dataclasses import dataclass
from enum import Enum
from qm_app.utils.logger import app_logger as logger

if TYPE_CHECKING:
    from qm_app.services.github_service.models.models import (
        GitHubPRData,
        FileChangeData,
        CommitActivityData,
    )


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
        llm_service: Optional[object] = None,
    ):
        """
        Initialize PRDataChunker.

        Args:
            config: Chunking configuration (uses defaults if None)
            llm_service: LLMService instance for token counting (creates new if None)
        """
        self.config = config or ChunkingConfig()
        self._llm_service = llm_service

    @property
    def llm_service(self):
        """Lazy-load LLMService to avoid circular imports."""
        if self._llm_service is None:
            from qm_app.services.llm.llm_service import get_llm_service
            self._llm_service = get_llm_service()
        return self._llm_service

    def count_tokens(self, text: str) -> int:
        """Count tokens in text using LLMService."""
        return self.llm_service.count_tokens(text)

    def chunk(self, pr_data: "GitHubPRData") -> Tuple[List[str], int]:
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

    def chunk_with_generic_chunker(self, pr_data: "GitHubPRData") -> Tuple[List[str], int]:
        """
        Chunk PR data using the generic TextContentChunker.

        This method uses the shared TextContentChunker via ChunkableGitHubPR adapter,
        providing better code reuse with Confluence and other content types.

        Args:
            pr_data: The GitHubPRData to chunk

        Returns:
            Tuple of (list of text chunks, total token count)
        """
        from qm_app.services.shared.text_chunker import (
            TextContentChunker,
            ChunkingConfig as GenericChunkingConfig,
            OversizedContentStrategy,
        )
        from qm_app.services.github_service.utils.pr_content_adapter import (
            ChunkableGitHubPR,
        )

        # Map PR chunker config to generic chunker config
        strategy_map = {
            OversizedLineStrategy.TRUNCATE: OversizedContentStrategy.TRUNCATE,
            OversizedLineStrategy.FORCE_SPLIT: OversizedContentStrategy.FORCE_SPLIT,
            OversizedLineStrategy.PLACEHOLDER: OversizedContentStrategy.PLACEHOLDER,
        }

        generic_config = GenericChunkingConfig(
            max_chunk_tokens=self.config.max_chunk_tokens,
            overlap_tokens=self.config.overlap_tokens,
            include_header_in_each_chunk=self.config.include_header_in_each_chunk,
            oversized_strategy=strategy_map.get(
                self.config.oversized_line_strategy,
                OversizedContentStrategy.TRUNCATE,
            ),
            oversized_context_chars=self.config.oversized_line_context_chars,
        )

        # Create chunker with token counter
        chunker = TextContentChunker(
            config=generic_config,
            token_counter=self.count_tokens,
        )

        # Create adapter and chunk
        adapter = ChunkableGitHubPR(pr_data=pr_data)
        chunks, total_tokens = chunker.chunk(adapter)

        logger.info(
            f"PR {pr_data.pr_url} chunked with generic chunker: "
            f"{len(chunks)} chunks, {total_tokens} tokens"
        )

        return chunks, total_tokens

    def _build_header_chunk(self, pr_data: "GitHubPRData") -> str:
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
                    new_lines, new_tokens_val = self._create_continuation_header(
                        pr_data.pr_url, "File Changes (continued)", header_tokens
                    )
                    current_lines = list(new_lines)
                    current_tokens = new_tokens_val
                else:
                    # Start new chunk with overflow file
                    new_lines, new_tokens_val = self._create_continuation_header(
                        pr_data.pr_url, "File Changes (continued)", header_tokens
                    )
                    current_lines = list(new_lines)
                    current_tokens = new_tokens_val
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
        new_lines, current_tokens = self._create_continuation_header(
            pr_data.pr_url,
            f"Commits ({len(pr_data.commits)} commits)",
            header_tokens,
        )
        current_lines = list(new_lines)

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

                new_lines, current_tokens = self._create_continuation_header(
                    pr_data.pr_url, "Commits (continued)", header_tokens
                )
                current_lines = list(new_lines)
                current_lines.extend([commit_text, ""])
                current_tokens += commit_tokens + 10

        # Don't forget last chunk
        if current_tokens > 100:
            chunks.append("\n".join(current_lines))

        return chunks

    def _build_hierarchical_chunks(self, pr_data: "GitHubPRData") -> List[str]:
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
        file_change: "FileChangeData",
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
                new_lines, new_tokens_val = self._create_patch_continuation_header(
                    file_change.filename
                )
                current_lines = list(new_lines)
                current_tokens = new_tokens_val
            elif isinstance(overflow, str):
                # Either truncated/placeholder or normal line needing new chunk
                is_oversized_result = "truncated" in overflow.lower() or "too long" in overflow.lower()
                if is_oversized_result:
                    if current_tokens > file_header_tokens:
                        chunks.append("\n".join(current_lines))
                        new_lines, new_tokens_val = self._create_patch_continuation_header(
                            file_change.filename
                        )
                        current_lines = list(new_lines)
                        current_tokens = new_tokens_val
                    current_lines.append(overflow)
                    current_tokens += self.count_tokens(overflow) + 1
                else:
                    # Normal line that needs new chunk
                    chunks.append("\n".join(current_lines))
                    new_lines, new_tokens_val = self._create_patch_continuation_header(
                        file_change.filename
                    )
                    current_lines = list(new_lines)
                    current_tokens = new_tokens_val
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
    llm_service: Optional[object] = None,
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
