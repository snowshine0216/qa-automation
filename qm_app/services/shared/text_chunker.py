"""
Generic Text Content Chunker - Token-aware chunking for LLM consumption.

Implements a hierarchical chunking strategy that can be reused by:
- Confluence page extraction
- GitHub PR data processing
- Any text content that needs LLM-friendly chunking

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md - Section 3

Usage:
    >>> from qm_app.services.shared.text_chunker import TextContentChunker, ChunkingConfig
    >>> chunker = TextContentChunker(config=ChunkingConfig(max_chunk_tokens=8000))
    >>> chunks, total_tokens = chunker.chunk_text("large content here...")
"""

from typing import Protocol, List, Optional, Tuple, Callable, runtime_checkable
from dataclasses import dataclass
from enum import Enum

from qm_app.utils.logger import app_logger as logger


class OversizedContentStrategy(Enum):
    """Strategy for handling content that exceeds max_chunk_tokens."""
    TRUNCATE = "truncate"       # Truncate with "[truncated: X tokens]" suffix
    FORCE_SPLIT = "force_split"  # Split mid-content into multiple chunks
    PLACEHOLDER = "placeholder"  # Replace entire content with placeholder


@dataclass(frozen=True)
class ChunkingConfig:
    """
    Configuration for text content chunking.

    Attributes:
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
        overlap_tokens: Overlap between chunks for context (default: 200)
        include_header_in_each_chunk: Repeat header in each chunk (default: True)
        oversized_strategy: How to handle oversized content (default: TRUNCATE)
        oversized_context_chars: Characters to preserve when truncating (default: 500)
    """
    max_chunk_tokens: int = 10000
    overlap_tokens: int = 200
    include_header_in_each_chunk: bool = True
    oversized_strategy: OversizedContentStrategy = OversizedContentStrategy.TRUNCATE
    oversized_context_chars: int = 500


@dataclass(frozen=True)
class ContentSection:
    """
    A section of content to be chunked.

    Represents a logical unit (e.g., a file, a table, a paragraph block)
    that should ideally stay together but can be split if too large.
    """
    name: str              # Section identifier (e.g., "file:main.py", "table:1")
    content: str           # The actual content
    priority: int = 0      # Higher priority sections placed first
    splittable: bool = True  # Whether this section can be split


@runtime_checkable
class ChunkableContent(Protocol):
    """
    Protocol for content that can be chunked.

    Any class implementing this protocol can be chunked by TextContentChunker.
    This allows both Confluence pages and GitHub PRs to use the same chunker.
    """

    def get_header(self) -> str:
        """Return the header/context that should appear in each chunk."""
        ...

    def get_sections(self) -> List[ContentSection]:
        """Return the content divided into logical sections."""
        ...

    def get_identifier(self) -> str:
        """Return a unique identifier for this content (for logging/continuation)."""
        ...


class TextContentChunker:
    """
    Generic token-aware content chunker.

    Implements hierarchical chunking strategy:
    1. If total content fits in limit, return as single chunk
    2. If not, chunk by sections (preserving section boundaries)
    3. If individual sections are too large, split them
    4. Handle oversized lines using configurable strategy

    Usage:
        >>> chunker = TextContentChunker(config=ChunkingConfig(max_chunk_tokens=8000))
        >>> chunks, total = chunker.chunk_text("long content...")
        >>> for chunk in chunks:
        ...     result = await llm.analyze(chunk)
    """

    def __init__(
        self,
        config: Optional[ChunkingConfig] = None,
        token_counter: Optional[Callable[[str], int]] = None,
    ):
        """
        Initialize TextContentChunker.

        Args:
            config: Chunking configuration (uses defaults if None)
            token_counter: Function to count tokens (uses LLMService if None)
        """
        self.config = config or ChunkingConfig()
        self._token_counter = token_counter

    @property
    def token_counter(self) -> Callable[[str], int]:
        """Lazy-load token counter from LLMService."""
        if self._token_counter is None:
            from qm_app.services.llm.llm_service import get_llm_service
            self._token_counter = get_llm_service().count_tokens
        return self._token_counter

    def count_tokens(self, text: str) -> int:
        """Count tokens in text using the tokenizer (accurate but slower)."""
        return self.token_counter(text)

    # =========================================================================
    # Fast Token Estimation (for line-level decisions)
    # =========================================================================

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """
        Fast token estimation using character count.

        Uses ~4 characters per token as a conservative estimate.
        This is much faster than actual tokenization and suitable
        for line-level chunking decisions.

        Args:
            text: Text to estimate tokens for

        Returns:
            Estimated token count (tends to overestimate for safety)
        """
        if not text:
            return 0
        # ~4 chars per token for English, use 3.5 to be conservative
        return max(1, len(text) // 3 + 1)

    def _estimate_tokens_batch(self, lines: List[str]) -> List[int]:
        """
        Batch estimate tokens for multiple lines.

        Pure function - no external calls.

        Args:
            lines: List of text lines

        Returns:
            List of estimated token counts
        """
        return [self._estimate_tokens(line) for line in lines]

    # =========================================================================
    # Main Public Interface
    # =========================================================================

    def chunk(self, content: ChunkableContent) -> Tuple[List[str], int]:
        """
        Chunk content into LLM-digestible pieces.

        Args:
            content: Any object implementing ChunkableContent protocol

        Returns:
            Tuple of (list of text chunks, total token count)
        """
        header = content.get_header()
        sections = content.get_sections()
        identifier = content.get_identifier()

        # Build full text to check if chunking is needed
        full_text = self._build_full_text(header, sections)
        total_tokens = self.count_tokens(full_text)

        if total_tokens <= self.config.max_chunk_tokens:
            logger.debug(f"Content {identifier} fits in single chunk ({total_tokens} tokens)")
            return [full_text], total_tokens

        logger.info(
            f"Content {identifier} requires chunking "
            f"({total_tokens} tokens > {self.config.max_chunk_tokens})"
        )

        chunks = self._build_hierarchical_chunks(header, sections, identifier)
        return chunks, total_tokens

    def chunk_text(
        self,
        text: str,
        header: str = "",
        identifier: str = "",
    ) -> Tuple[List[str], int]:
        """
        Simple text chunking without section awareness.

        Args:
            text: Plain text to chunk
            header: Optional header for chunks
            identifier: Optional identifier for continuation headers

        Returns:
            Tuple of (list of text chunks, total token count)
        """
        total_tokens = self.count_tokens(text)
        header_tokens = self.count_tokens(header) if header else 0

        if total_tokens + header_tokens <= self.config.max_chunk_tokens:
            full_text = f"{header}\n\n{text}" if header else text
            return [full_text], total_tokens + header_tokens

        logger.info(
            f"Text requires chunking ({total_tokens + header_tokens} tokens > "
            f"{self.config.max_chunk_tokens})"
        )

        chunks = self._split_text_by_lines(text, header, identifier)
        return chunks, total_tokens + header_tokens

    # =========================================================================
    # Pure Helper Functions
    # =========================================================================

    def _build_full_text(self, header: str, sections: List[ContentSection]) -> str:
        """Build full text from header and sections. Pure function."""
        parts = [header] if header else []
        parts.extend(section.content for section in sections)
        return "\n\n".join(parts)

    def _create_continuation_header(
        self,
        identifier: str,
        section_name: str,
    ) -> Tuple[List[str], int]:
        """
        Create a continuation header for a new chunk.

        Pure function - no side effects.

        Returns:
            Tuple of (header_lines, estimated_tokens)
        """
        if self.config.include_header_in_each_chunk:
            lines = [f"[Continued from {identifier}]", "", f"## {section_name}"]
            return (lines, self.count_tokens("\n".join(lines)))
        lines = [f"## {section_name}"]
        return (lines, 50)

    def _build_hierarchical_chunks(
        self,
        header: str,
        sections: List[ContentSection],
        identifier: str,
    ) -> List[str]:
        """
        Build chunks using hierarchical strategy.

        Orchestrator function using functional pipeline:
        1. Annotate sections with pre-computed token counts
        2. Partition into fitting vs oversized sections
        3. Pack fitting sections into bins
        4. Split oversized sections
        5. Format bins to final chunks

        Strategy:
        - Header always goes in chunk 1
        - Sections are grouped into chunks by token count
        - Large sections are split if splittable
        - Each chunk includes a continuation header for context
        """
        max_tokens = self.config.max_chunk_tokens
        header_tokens = self.count_tokens(header) if header else 0
        available_tokens = max_tokens - header_tokens - 50  # Reserve for margins

        # Phase 1: Annotate - pre-compute all token counts once
        annotated = self._annotate_sections(sections)

        # Phase 2: Partition - separate fitting from oversized
        fitting, oversized = self._partition_sections(annotated, available_tokens)

        # Phase 3: Pack fitting sections into bins
        bins = self._pack_sections_into_bins(fitting, available_tokens)

        # Phase 4: Format bins and split oversized to final chunks
        return self._format_bins_to_chunks(
            bins=bins,
            oversized=oversized,
            header=header,
            header_tokens=header_tokens,
            identifier=identifier,
            max_tokens=max_tokens,
        )

    # =========================================================================
    # Hierarchical Chunking Pipeline - Pure Helper Functions
    # =========================================================================

    def _annotate_sections(
        self,
        sections: List[ContentSection],
    ) -> List[Tuple[ContentSection, int]]:
        """
        Phase 1: Annotate sections with pre-computed token counts.

        Pure function - computes tokens once per section.

        Args:
            sections: List of content sections

        Returns:
            List of (section, token_count) tuples sorted by priority
        """
        annotated = [(s, self.count_tokens(s.content)) for s in sections]
        return sorted(annotated, key=lambda x: x[0].priority)

    def _partition_sections(
        self,
        annotated: List[Tuple[ContentSection, int]],
        available_tokens: int,
    ) -> Tuple[List[Tuple[ContentSection, int]], List[Tuple[ContentSection, int]]]:
        """
        Phase 2: Partition sections into fitting and oversized.

        Pure function - no mutation.

        Args:
            annotated: List of (section, token_count) tuples
            available_tokens: Max tokens available per chunk

        Returns:
            Tuple of (fitting_sections, oversized_sections)
        """
        fitting = []
        oversized = []

        for section, tokens in annotated:
            if tokens > available_tokens and section.splittable:
                oversized.append((section, tokens))
            else:
                fitting.append((section, tokens))

        return fitting, oversized

    def _pack_sections_into_bins(
        self,
        sections: List[Tuple[ContentSection, int]],
        available_tokens: int,
    ) -> List[List[Tuple[ContentSection, int]]]:
        """
        Phase 3: Pack fitting sections into bins using first-fit algorithm.

        Pure function - greedy bin packing.

        Args:
            sections: List of (section, token_count) tuples
            available_tokens: Max tokens per bin

        Returns:
            List of bins, where each bin is a list of (section, tokens) tuples
        """
        if not sections:
            return []

        bins: List[List[Tuple[ContentSection, int]]] = []
        bin_tokens: List[int] = []

        for section, tokens in sections:
            margin = 20  # Token margin between sections

            # Try to fit in existing bin
            placed = False
            for i, current_tokens in enumerate(bin_tokens):
                if current_tokens + tokens + margin <= available_tokens:
                    bins[i].append((section, tokens))
                    bin_tokens[i] += tokens + margin
                    placed = True
                    break

            # Create new bin if needed
            if not placed:
                bins.append([(section, tokens)])
                bin_tokens.append(tokens)

        return bins

    def _format_bins_to_chunks(
        self,
        bins: List[List[Tuple[ContentSection, int]]],
        oversized: List[Tuple[ContentSection, int]],
        header: str,
        header_tokens: int,
        identifier: str,
        max_tokens: int,
    ) -> List[str]:
        """
        Phase 4: Format bins and oversized sections to final chunks.

        Orchestrator for final formatting.

        Args:
            bins: Packed bins of fitting sections
            oversized: Sections that need splitting
            header: Original header
            header_tokens: Pre-computed header tokens
            identifier: Content identifier
            max_tokens: Max tokens per chunk

        Returns:
            List of formatted chunk strings
        """
        chunks: List[str] = []

        # Format first bin with header
        if bins:
            first_bin = bins[0]
            first_chunk_parts = [header] if header else []
            first_chunk_parts.extend(section.content for section, _ in first_bin)
            chunks.append("\n\n".join(first_chunk_parts))

            # Format remaining bins with continuation header
            for bin_sections in bins[1:]:
                chunk_parts = self._create_chunk_parts_with_continuation(
                    bin_sections, identifier
                )
                chunks.append("\n\n".join(chunk_parts))

        # Process oversized sections - split and append
        for section, _ in oversized:
            section_chunks = self._split_large_section(
                section, max_tokens, header, identifier
            )
            chunks.extend(section_chunks)

        # Handle edge case: no fitting sections, only oversized
        if not bins and not oversized:
            if header:
                chunks.append(header)

        return chunks

    def _create_chunk_parts_with_continuation(
        self,
        bin_sections: List[Tuple[ContentSection, int]],
        identifier: str,
    ) -> List[str]:
        """
        Create chunk parts with continuation header.

        Pure function.

        Args:
            bin_sections: Sections in this bin
            identifier: Content identifier

        Returns:
            List of string parts to join
        """
        parts = []
        if self.config.include_header_in_each_chunk:
            parts.append(f"[Continued from {identifier}]")
        parts.extend(section.content for section, _ in bin_sections)
        return parts

    def _split_large_section(
        self,
        section: ContentSection,
        max_tokens: int,
        header: str,
        identifier: str,
    ) -> List[str]:
        """
        Split a large section into multiple chunks.

        Optimized with fast token estimation for line-level decisions.
        Uses character-based estimation to avoid expensive tokenizer calls.
        """
        chunks: List[str] = []
        # Use exact tokenization only for header (called once)
        header_tokens = self._estimate_tokens(header) if header else 0
        available_tokens = max_tokens - header_tokens - 100

        # Pre-compute all line token estimates in one pass
        lines = section.content.split('\n')
        line_token_estimates = self._estimate_tokens_batch(lines)

        # Threshold for detecting potentially oversized lines (use exact check)
        oversized_threshold = available_tokens * 0.8

        section_header = f"## {section.name}"
        current_lines = [section_header]
        current_tokens = self._estimate_tokens(section_header)

        for line, estimated_tokens in zip(lines, line_token_estimates):
            # Only do exact tokenization for potentially oversized lines
            if estimated_tokens > oversized_threshold:
                exact_tokens = self.count_tokens(line)
                if exact_tokens > available_tokens:
                    processed = self._handle_oversized_line(
                        line, exact_tokens, available_tokens, section.name
                    )
                    if isinstance(processed, list):
                        # Force-split result
                        if current_tokens > 50:
                            chunks.append("\n".join(current_lines))
                        chunks.extend(processed)
                        current_lines = [f"## {section.name} (continued)"]
                        current_tokens = 50
                    else:
                        # Truncated/placeholder result
                        processed_tokens = self._estimate_tokens(processed)
                        if current_tokens + processed_tokens > max_tokens:
                            chunks.append("\n".join(current_lines))
                            current_lines = [f"## {section.name} (continued)"]
                            current_tokens = 50
                        current_lines.append(processed)
                        current_tokens += processed_tokens
                    continue
                # Not actually oversized, use exact count
                line_tokens = exact_tokens
            else:
                line_tokens = estimated_tokens

            # Line fits in current chunk
            if current_tokens + line_tokens + 1 <= available_tokens:
                current_lines.append(line)
                current_tokens += line_tokens + 1
            else:
                # Save current chunk and start new one
                if current_tokens > 50:
                    if self.config.include_header_in_each_chunk:
                        chunk_text = f"[Continued from {identifier}]\n\n" + "\n".join(current_lines)
                    else:
                        chunk_text = "\n".join(current_lines)
                    chunks.append(chunk_text)

                current_lines = [f"## {section.name} (continued)", line]
                current_tokens = 50 + line_tokens

        # Save last chunk
        if current_tokens > 50:
            if self.config.include_header_in_each_chunk and chunks:
                chunk_text = f"[Continued from {identifier}]\n\n" + "\n".join(current_lines)
            else:
                chunk_text = "\n".join(current_lines)
            chunks.append(chunk_text)

        return chunks

    def _split_text_by_lines(
        self,
        text: str,
        header: str,
        identifier: str,
    ) -> List[str]:
        """
        Split plain text by lines into chunks.

        Optimized with fast token estimation for line-level decisions.
        Uses character-based estimation to avoid expensive tokenizer calls.
        """
        chunks: List[str] = []
        header_tokens = self._estimate_tokens(header) if header else 0
        max_tokens = self.config.max_chunk_tokens
        available_tokens = max_tokens - header_tokens - 50

        # Pre-compute all line token estimates in one pass
        lines = text.split('\n')
        line_token_estimates = self._estimate_tokens_batch(lines)

        # Threshold for detecting potentially oversized lines
        oversized_threshold = available_tokens * 0.8

        current_lines = [header] if header else []
        current_tokens = header_tokens

        for line, estimated_tokens in zip(lines, line_token_estimates):
            # Only do exact tokenization for potentially oversized lines
            if estimated_tokens > oversized_threshold:
                exact_tokens = self.count_tokens(line)
                if exact_tokens > available_tokens:
                    processed = self._handle_oversized_line(
                        line, exact_tokens, available_tokens, identifier or "content"
                    )
                    if isinstance(processed, list):
                        if current_tokens > header_tokens + 10:
                            chunks.append("\n".join(current_lines))
                        chunks.extend(processed)
                        if self.config.include_header_in_each_chunk and header:
                            current_lines = [f"[Continued from {identifier}]"]
                            current_tokens = 50
                        else:
                            current_lines = []
                            current_tokens = 0
                    else:
                        processed_tokens = self._estimate_tokens(processed)
                        if current_tokens + processed_tokens > max_tokens:
                            chunks.append("\n".join(current_lines))
                            if self.config.include_header_in_each_chunk and header:
                                current_lines = [f"[Continued from {identifier}]"]
                                current_tokens = 50
                            else:
                                current_lines = []
                                current_tokens = 0
                        current_lines.append(processed)
                        current_tokens += processed_tokens
                    continue
                # Not actually oversized, use exact count
                line_tokens = exact_tokens
            else:
                line_tokens = estimated_tokens

            if current_tokens + line_tokens + 1 <= max_tokens:
                current_lines.append(line)
                current_tokens += line_tokens + 1
            else:
                if current_tokens > header_tokens + 10:
                    chunks.append("\n".join(current_lines))

                if self.config.include_header_in_each_chunk and header:
                    current_lines = [f"[Continued from {identifier}]", line]
                    current_tokens = 50 + line_tokens
                else:
                    current_lines = [line]
                    current_tokens = line_tokens

        if current_lines:
            chunks.append("\n".join(current_lines))

        return chunks

    # =========================================================================
    # Oversized Line Handling Strategies
    # =========================================================================

    def _handle_oversized_line(
        self,
        line: str,
        line_tokens: int,
        max_tokens: int,
        context_name: str,
    ) -> str | List[str]:
        """
        Handle a single line that exceeds max_chunk_tokens.

        Dispatcher function - routes to appropriate strategy handler.
        """
        strategy = self.config.oversized_strategy

        logger.warning(
            f"Oversized line detected in {context_name}: {line_tokens} tokens > {max_tokens} max. "
            f"Applying strategy: {strategy.value}"
        )

        if strategy == OversizedContentStrategy.PLACEHOLDER:
            return self._apply_placeholder_strategy(line_tokens, context_name)

        if strategy == OversizedContentStrategy.TRUNCATE:
            return self._apply_truncate_strategy(line, line_tokens)

        if strategy == OversizedContentStrategy.FORCE_SPLIT:
            return self._apply_force_split_strategy(line, line_tokens, max_tokens, context_name)

        # Fallback to placeholder
        return f"[Content too long: {line_tokens} tokens]"

    def _apply_placeholder_strategy(self, line_tokens: int, context_name: str) -> str:
        """Apply placeholder strategy for oversized lines. Pure function."""
        return f"[Content too long: {line_tokens} tokens - likely minified code in {context_name}]"

    def _apply_truncate_strategy(self, line: str, line_tokens: int) -> str:
        """Apply truncate strategy for oversized lines. Pure function."""
        context_chars = self.config.oversized_context_chars

        if len(line) <= context_chars * 2:
            return f"[Truncated: {line_tokens} tokens]\n{line[:context_chars]}..."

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
        context_name: str,
    ) -> List[str]:
        """Apply force-split strategy for oversized lines. Pure function."""
        chars_per_token = len(line) / line_tokens
        chars_per_chunk = int((max_tokens - 100) * chars_per_token)

        return [
            f"[{context_name} - oversized line part {i + 1}]\n{line[pos:pos + chars_per_chunk]}"
            for i, pos in enumerate(range(0, len(line), chars_per_chunk))
        ]


# =============================================================================
# Singleton Factory
# =============================================================================

_chunker_instance: Optional[TextContentChunker] = None


def get_text_content_chunker(
    config: Optional[ChunkingConfig] = None,
    token_counter: Optional[Callable[[str], int]] = None,
) -> TextContentChunker:
    """
    Get TextContentChunker instance.

    Creates a new instance with provided config, or returns cached instance
    with default config.

    Args:
        config: Optional chunking configuration
        token_counter: Optional token counting function

    Returns:
        TextContentChunker instance
    """
    global _chunker_instance

    if config is not None or token_counter is not None:
        return TextContentChunker(config=config, token_counter=token_counter)

    if _chunker_instance is None:
        _chunker_instance = TextContentChunker()

    return _chunker_instance


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "OversizedContentStrategy",
    "ChunkingConfig",
    "ContentSection",
    "ChunkableContent",
    "TextContentChunker",
    "get_text_content_chunker",
]
