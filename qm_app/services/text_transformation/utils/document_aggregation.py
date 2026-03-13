"""
Document aggregation utilities for text transformation service.

Handles aggregation of documents from multiple source files with
scoring and token limit management.
"""

import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from collections import defaultdict

from qm_app.utils.logger import app_logger as logger


@dataclass
class FileDocumentGroup:
    """
    Group of documents from a single source file.

    Attributes:
        file_id: Unique identifier for the source file
        doc_ids: List of document IDs within this file
        score: Aggregated score for this file group
        documents: List of document objects in this group
    """
    file_id: str
    doc_ids: List[int] = field(default_factory=list)
    score: float = 0.0
    documents: List[Any] = field(default_factory=list)


class DocumentAggregator:
    """
    Aggregates documents from multiple source files.

    Responsible for:
    - Grouping documents by source file
    - Calculating group scores (max for rerank, min otherwise)
    - Enforcing token limits
    - Handling fragmentation (3+ files returns empty)

    Example:
        >>> aggregator = DocumentAggregator(llm_service=llm_service)
        >>> result = aggregator.aggregate_documents(
        ...     source_documents=docs,
        ...     limited_token_nums=80000,
        ...     rerank=False
        ... )
    """

    def __init__(
        self,
        llm_service: Any,
        document_retriever: Optional[Any] = None
    ):
        """
        Initialize DocumentAggregator.

        Args:
            llm_service: LLMService instance for token counting
            document_retriever: Optional DocumentRetriever for complete document retrieval
        """
        self.llm_service = llm_service
        self.document_retriever = document_retriever

    def aggregate_documents(
        self,
        source_documents: List[Any],
        limited_token_nums: int,
        rerank: bool = False
    ) -> List[Any]:
        """
        Aggregate documents from multiple sources.

        Strategy:
        - Group documents by file_id
        - If 3+ files, return empty (too fragmented)
        - Calculate token counts and enforce limits
        - Return aggregated documents within token limit

        Args:
            source_documents: List of document objects with metadata
            limited_token_nums: Maximum tokens allowed
            rerank: If True, use max score; if False, use min score

        Returns:
            List of aggregated documents within token limit,
            or empty list if too fragmented or over limit
        """
        if not source_documents:
            return []

        # Group documents by file_id
        file_groups = self._group_by_file(source_documents)

        # Check for fragmentation (3+ files)
        if len(file_groups) >= 3:
            logger.info(
                f"Documents from {len(file_groups)} files detected. "
                f"Too fragmented for aggregation, returning empty."
            )
            return []

        # Calculate scores for each group
        scored_groups = []
        for file_id, docs in file_groups.items():
            score = self._calculate_group_score(docs, file_id, rerank)
            group = FileDocumentGroup(
                file_id=file_id,
                doc_ids=[self._extract_doc_id_number(d.metadata.get('doc_id', '0')) for d in docs],
                score=score,
                documents=docs
            )
            scored_groups.append(group)

        # Sort by score (highest first)
        scored_groups.sort(key=lambda g: g.score, reverse=True)

        # Aggregate documents within token limit
        result_documents = []
        current_tokens = 0

        for group in scored_groups:
            group_tokens = self._count_tokens_from_docs(group.documents)

            if current_tokens + group_tokens <= limited_token_nums:
                result_documents.extend(group.documents)
                current_tokens += group_tokens
            else:
                # Token limit reached
                logger.info(
                    f"Token limit reached. "
                    f"Current: {current_tokens}, Limit: {limited_token_nums}"
                )
                break

        # If using document retriever, try to get complete documents
        if self.document_retriever and result_documents:
            result_documents = self._try_get_complete_documents(result_documents)

        return result_documents

    def _group_by_file(
        self,
        documents: List[Any]
    ) -> Dict[str, List[Any]]:
        """Group documents by their file_id."""
        file_groups: Dict[str, List[Any]] = defaultdict(list)

        for doc in documents:
            file_id = doc.metadata.get('file_id', 'unknown')
            file_groups[file_id].append(doc)

        return dict(file_groups)

    def _calculate_group_score(
        self,
        documents: List[Any],
        file_id: str,
        rerank: bool
    ) -> float:
        """
        Calculate aggregate score for a document group.

        Args:
            documents: List of documents in the group
            file_id: File identifier (for logging)
            rerank: If True, use max score; if False, use min score

        Returns:
            Aggregated score for the group
        """
        if not documents:
            return 0.0

        scores = [doc.metadata.get('score', 0.0) for doc in documents]

        if rerank:
            return max(scores)
        else:
            return min(scores)

    def _extract_doc_id_number(self, doc_id: str) -> int:
        """
        Extract numeric portion from doc_id string.

        Args:
            doc_id: Document ID string like 'd_0' or 'prefix_123'

        Returns:
            Extracted number, or 0 if extraction fails
        """
        if not doc_id:
            return 0

        # Try to find number at the end after underscore
        match = re.search(r'_(\d+)$', doc_id)
        if match:
            return int(match.group(1))

        # Try to find any number
        match = re.search(r'(\d+)', doc_id)
        if match:
            return int(match.group(1))

        return 0

    def _count_tokens_from_docs(self, documents: List[Any]) -> int:
        """
        Count total tokens in a list of documents.

        Args:
            documents: List of document objects

        Returns:
            Total token count
        """
        if not documents:
            return 0

        combined_text = ' '.join(doc.text for doc in documents)
        return self.llm_service.count_tokens(combined_text)

    def _try_get_complete_documents(
        self,
        documents: List[Any]
    ) -> List[Any]:
        """
        Try to get complete documents using document retriever.

        Args:
            documents: List of partial documents

        Returns:
            List of complete documents (or original if retrieval fails)
        """
        if not self.document_retriever:
            return documents

        complete_docs = []
        for doc in documents:
            try:
                complete_doc, error = self.document_retriever.get_completed_document(doc)
                if complete_doc and not error:
                    complete_docs.append(complete_doc)
                else:
                    complete_docs.append(doc)
            except Exception as e:
                logger.warning(f"Failed to get complete document: {e}")
                complete_docs.append(doc)

        return complete_docs


def aggregate_documents(
    source_documents: List[Any],
    limited_token_nums: int,
    llm_service: Any,
    rerank: bool = False,
    document_retriever: Optional[Any] = None
) -> List[Any]:
    """
    Convenience function for document aggregation.

    Creates a DocumentAggregator and performs aggregation.

    Args:
        source_documents: List of document objects
        limited_token_nums: Maximum tokens allowed
        llm_service: LLMService for token counting
        rerank: If True, use max score; if False, use min score
        document_retriever: Optional retriever for complete documents

    Returns:
        Aggregated list of documents
    """
    aggregator = DocumentAggregator(
        llm_service=llm_service,
        document_retriever=document_retriever
    )

    return aggregator.aggregate_documents(
        source_documents=source_documents,
        limited_token_nums=limited_token_nums,
        rerank=rerank
    )
