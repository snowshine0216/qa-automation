"""Tests for batch utility functions."""

from qm_app.services.qa_service.qa_assistant_agent.utils.batch_utils import chunk_issues


class TestChunkIssues:
    """Test suite for chunk_issues function."""

    def test_chunk_exact_fit(self):
        """Test chunking when list size is exact multiple of batch size."""
        issues = list(range(10))  # [0, 1, 2, ..., 9]
        batches = chunk_issues(issues, batch_size=2)

        assert len(batches) == 5
        assert batches == [[0, 1], [2, 3], [4, 5], [6, 7], [8, 9]]

    def test_chunk_with_remainder(self):
        """Test chunking when list has remainder."""
        issues = list(range(5))  # [0, 1, 2, 3, 4]
        batches = chunk_issues(issues, batch_size=2)

        assert len(batches) == 3
        assert batches == [[0, 1], [2, 3], [4]]

    def test_single_batch(self):
        """Test when all items fit in single batch."""
        issues = list(range(5))
        batches = chunk_issues(issues, batch_size=10)

        assert len(batches) == 1
        assert batches == [[0, 1, 2, 3, 4]]

    def test_batch_size_one(self):
        """Test chunking with batch size of 1."""
        issues = list(range(3))
        batches = chunk_issues(issues, batch_size=1)

        assert len(batches) == 3
        assert batches == [[0], [1], [2]]

    def test_empty_list(self):
        """Test chunking empty list."""
        batches = chunk_issues([], batch_size=10)

        assert batches == []

    def test_exactly_batch_size(self):
        """Test when list size equals batch size (edge case from TDD plan)."""
        issues = list(range(10))
        batches = chunk_issues(issues, batch_size=10)

        assert len(batches) == 1
        assert batches == [list(range(10))]

    def test_with_objects(self):
        """Test chunking with custom objects (not just primitives)."""
        from qm_app.services.qa_service.qa_assistant_agent.models.rca_models import RCAIssue

        issues = [
            RCAIssue(key="PROJ-1", latest_status="RCA 1"),
            RCAIssue(key="PROJ-2", latest_status="RCA 2"),
            RCAIssue(key="PROJ-3", latest_status="RCA 3"),
        ]

        batches = chunk_issues(issues, batch_size=2)

        assert len(batches) == 2
        assert len(batches[0]) == 2
        assert len(batches[1]) == 1
        assert batches[0][0].key == "PROJ-1"
        assert batches[1][0].key == "PROJ-3"
