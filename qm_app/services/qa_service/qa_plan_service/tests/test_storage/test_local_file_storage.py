"""
Tests for Local File Storage Service

Tests the LocalFileStorageService implementation including:
- Save/load/delete operations
- Metadata management
- Streaming API
- Concurrency handling
"""

import asyncio
import json
import pytest
from pathlib import Path
from typing import Any

from qm_app.services.qa_service.qa_plan_service.config import LocalStorageConfig
from qm_app.services.qa_service.qa_plan_service.storage import (
    LocalFileStorageService,
    build_metadata_path,
    build_session_dir_path,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def local_storage_config(tmp_path: Path) -> LocalStorageConfig:
    """Create LocalStorageConfig pointing to temp directory."""
    return LocalStorageConfig(base_path=str(tmp_path))


@pytest.fixture
def storage_service(local_storage_config: LocalStorageConfig) -> LocalFileStorageService:
    """Create LocalFileStorageService instance."""
    return LocalFileStorageService(local_storage_config)


@pytest.fixture
def sample_content() -> str:
    """Sample markdown content for testing."""
    return """# QA Plan

## Overview
This is a sample QA plan for testing.

## Test Cases
1. Test case one
2. Test case two
"""


@pytest.fixture
def sample_metadata() -> dict[str, Any]:
    """Sample metadata for testing."""
    return {"user_id": "user-456", "topic": "login feature"}


# =============================================================================
# Happy Path Tests
# =============================================================================

class TestSaveArtifact:
    """Tests for save_artifact method."""

    @pytest.mark.asyncio
    async def test_save_artifact_creates_file(
        self,
        storage_service: LocalFileStorageService,
        sample_content: str,
    ) -> None:
        """TC-01: Save artifact creates file and returns path."""
        path = await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=sample_content,
            metadata={},
        )

        assert Path(path).exists()
        assert Path(path).name == "qa_plan.md"

    @pytest.mark.asyncio
    async def test_save_artifact_updates_metadata(
        self,
        storage_service: LocalFileStorageService,
        sample_content: str,
        sample_metadata: dict[str, Any],
    ) -> None:
        """TC-02: Save artifact updates metadata.json correctly."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=sample_content,
            metadata=sample_metadata,
        )

        metadata_path = build_metadata_path(
            build_session_dir_path(storage_service.base_path, "session-123")
        )
        assert metadata_path.exists()

        with open(metadata_path, "r") as f:
            metadata = json.load(f)

        assert metadata["session_id"] == "session-123"
        assert "qa_plan" in metadata["artifacts"]
        assert metadata["artifacts"]["qa_plan"]["version"] == 1
        assert metadata["artifacts"]["qa_plan"]["user_id"] == "user-456"

    @pytest.mark.asyncio
    async def test_save_multiple_artifacts_same_session(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-07: Save multiple artifact types in same session."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="research",
            document_type="background",
            content="# Background",
            metadata={},
        )
        await storage_service.save_artifact(
            session_id="session-123",
            stage="context",
            document_type="design",
            content="# Design",
            metadata={},
        )
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="# QA Plan",
            metadata={},
        )

        artifacts = await storage_service.list_session_artifacts("session-123")
        assert len(artifacts) == 3
        assert set(artifacts) == {"background", "design", "qa_plan"}


class TestLoadArtifact:
    """Tests for load_artifact method."""

    @pytest.mark.asyncio
    async def test_load_artifact_returns_content(
        self,
        storage_service: LocalFileStorageService,
        sample_content: str,
    ) -> None:
        """TC-03: Load existing artifact returns content."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=sample_content,
            metadata={},
        )

        loaded = await storage_service.load_artifact(
            session_id="session-123",
            document_type="qa_plan",
        )

        assert loaded == sample_content

    @pytest.mark.asyncio
    async def test_load_artifact_not_found(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-11: Load non-existent artifact raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError) as exc_info:
            await storage_service.load_artifact(
                session_id="nonexistent-session",
                document_type="qa_plan",
            )

        assert "Artifact not found" in str(exc_info.value)


class TestArtifactExists:
    """Tests for artifact_exists method."""

    @pytest.mark.asyncio
    async def test_artifact_exists_returns_true(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-04: Check existing artifact returns True."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="# QA Plan",
            metadata={},
        )

        exists = await storage_service.artifact_exists(
            session_id="session-123",
            document_type="qa_plan",
        )

        assert exists is True

    @pytest.mark.asyncio
    async def test_artifact_exists_returns_false(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-12: Check non-existent artifact returns False."""
        exists = await storage_service.artifact_exists(
            session_id="nonexistent-session",
            document_type="qa_plan",
        )

        assert exists is False


class TestListSessionArtifacts:
    """Tests for list_session_artifacts method."""

    @pytest.mark.asyncio
    async def test_list_session_artifacts(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-05: List all artifacts in session."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="research",
            document_type="background",
            content="# Background",
            metadata={},
        )
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="# QA Plan",
            metadata={},
        )

        artifacts = await storage_service.list_session_artifacts("session-123")

        assert len(artifacts) == 2
        assert "background" in artifacts
        assert "qa_plan" in artifacts

    @pytest.mark.asyncio
    async def test_list_session_artifacts_empty(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC: List artifacts for non-existent session returns empty."""
        artifacts = await storage_service.list_session_artifacts("nonexistent")

        assert artifacts == []


class TestDeleteArtifact:
    """Tests for delete_artifact method."""

    @pytest.mark.asyncio
    async def test_delete_artifact_removes_file(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-06: Delete existing artifact removes file."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="# QA Plan",
            metadata={},
        )

        deleted = await storage_service.delete_artifact(
            session_id="session-123",
            document_type="qa_plan",
        )

        assert deleted is True
        exists = await storage_service.artifact_exists(
            session_id="session-123",
            document_type="qa_plan",
        )
        assert exists is False

    @pytest.mark.asyncio
    async def test_delete_artifact_not_found(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-13: Delete non-existent artifact returns False."""
        deleted = await storage_service.delete_artifact(
            session_id="nonexistent-session",
            document_type="qa_plan",
        )

        assert deleted is False


class TestSearchArtifacts:
    """Tests for search_artifacts method."""

    @pytest.mark.asyncio
    async def test_search_artifacts_raises_not_implemented(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-14: Search in local mode raises NotImplementedError."""
        with pytest.raises(NotImplementedError) as exc_info:
            await storage_service.search_artifacts(query="test")

        assert "RAG mode" in str(exc_info.value)


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestEdgeCases:
    """Edge case tests for LocalFileStorageService."""

    @pytest.mark.asyncio
    async def test_save_empty_content(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-21: Save empty string creates file."""
        path = await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="",
            metadata={},
        )

        assert Path(path).exists()
        loaded = await storage_service.load_artifact(
            session_id="session-123",
            document_type="qa_plan",
        )
        assert loaded == ""

    @pytest.mark.asyncio
    async def test_save_large_content(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-22: Save large content (1MB) completes."""
        large_content = "x" * (1024 * 1024)  # 1MB

        path = await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=large_content,
            metadata={},
        )

        loaded = await storage_service.load_artifact(
            session_id="session-123",
            document_type="qa_plan",
        )
        assert loaded == large_content

    @pytest.mark.asyncio
    async def test_unicode_content(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-23: Save content with unicode is preserved."""
        unicode_content = "# 中文标题\n\n## 测试用例\n- 用例一 🎯\n- 用例二 ✅"

        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=unicode_content,
            metadata={},
        )

        loaded = await storage_service.load_artifact(
            session_id="session-123",
            document_type="qa_plan",
        )
        assert loaded == unicode_content

    @pytest.mark.asyncio
    async def test_overwrite_existing_artifact(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-24: Overwrite existing artifact."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="Version 1",
            metadata={},
        )
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="Version 2",
            metadata={},
        )

        loaded = await storage_service.load_artifact(
            session_id="session-123",
            document_type="qa_plan",
        )
        assert loaded == "Version 2"

        # Check version was incremented in metadata
        metadata = await storage_service.load_metadata("session-123")
        assert metadata["artifacts"]["qa_plan"]["version"] == 2


# =============================================================================
# Streaming API Tests
# =============================================================================

class TestStreamingAPI:
    """Tests for streaming artifact loading."""

    @pytest.mark.asyncio
    async def test_load_artifact_stream(
        self,
        storage_service: LocalFileStorageService,
        sample_content: str,
    ) -> None:
        """TC: Load artifact via stream."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=sample_content,
            metadata={},
        )

        chunks = []
        async for chunk in storage_service.load_artifact_stream(
            session_id="session-123",
            document_type="qa_plan",
        ):
            chunks.append(chunk)

        assert "".join(chunks) == sample_content

    @pytest.mark.asyncio
    async def test_load_artifact_stream_large_file(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-28: Stream large file in chunks."""
        # 256KB content
        large_content = "x" * (256 * 1024)
        chunk_size = 64 * 1024  # 64KB chunks

        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=large_content,
            metadata={},
        )

        chunks = []
        async for chunk in storage_service.load_artifact_stream(
            session_id="session-123",
            document_type="qa_plan",
            chunk_size=chunk_size,
        ):
            chunks.append(chunk)

        # Should have multiple chunks
        assert len(chunks) >= 4
        # Content should match
        assert "".join(chunks) == large_content

    @pytest.mark.asyncio
    async def test_load_artifact_stream_not_found(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC: Stream non-existent artifact raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            async for _ in storage_service.load_artifact_stream(
                session_id="nonexistent",
                document_type="qa_plan",
            ):
                pass

    @pytest.mark.asyncio
    async def test_stream_preserves_content(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-30: Stream concat equals full load."""
        content = "Line 1\nLine 2\nLine 3\n" * 1000

        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=content,
            metadata={},
        )

        # Load via stream
        chunks = []
        async for chunk in storage_service.load_artifact_stream(
            session_id="session-123",
            document_type="qa_plan",
            chunk_size=100,
        ):
            chunks.append(chunk)
        streamed_content = "".join(chunks)

        # Load full
        full_content = await storage_service.load_artifact(
            session_id="session-123",
            document_type="qa_plan",
        )

        assert streamed_content == full_content


# =============================================================================
# Size API Tests
# =============================================================================

class TestGetArtifactSize:
    """Tests for get_artifact_size method."""

    @pytest.mark.asyncio
    async def test_get_artifact_size(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-29: Get artifact size returns correct byte count."""
        content = "Hello, World!"  # 13 bytes

        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=content,
            metadata={},
        )

        size = await storage_service.get_artifact_size(
            session_id="session-123",
            document_type="qa_plan",
        )

        assert size == 13

    @pytest.mark.asyncio
    async def test_get_artifact_size_not_found(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC: Get size for non-existent artifact returns 0."""
        size = await storage_service.get_artifact_size(
            session_id="nonexistent",
            document_type="qa_plan",
        )

        assert size == 0

    @pytest.mark.asyncio
    async def test_get_artifact_size_unicode(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC: Size correctly counts UTF-8 bytes."""
        content = "中文"  # 6 bytes in UTF-8 (3 bytes per character)

        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=content,
            metadata={},
        )

        size = await storage_service.get_artifact_size(
            session_id="session-123",
            document_type="qa_plan",
        )

        assert size == 6


# =============================================================================
# Concurrency Tests
# =============================================================================

class TestConcurrency:
    """Tests for concurrent operations."""

    @pytest.mark.asyncio
    async def test_concurrent_saves_same_session(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-25: Parallel saves to session work correctly."""
        doc_types = ["background", "design", "qa_plan", "review"]

        async def save_doc(doc_type: str) -> str:
            return await storage_service.save_artifact(
                session_id="session-123",
                stage="test",
                document_type=doc_type,  # type: ignore
                content=f"# {doc_type.title()}",
                metadata={},
            )

        # Run all saves concurrently
        paths = await asyncio.gather(*[save_doc(dt) for dt in doc_types])

        # All files should exist
        assert len(paths) == 4
        artifacts = await storage_service.list_session_artifacts("session-123")
        assert len(artifacts) == 4

    @pytest.mark.asyncio
    async def test_concurrent_metadata_updates_no_corruption(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-27: Parallel saves produce consistent metadata."""
        doc_types = ["background", "design", "qa_plan"]

        async def save_doc(doc_type: str) -> None:
            for i in range(3):
                await storage_service.save_artifact(
                    session_id="session-123",
                    stage="test",
                    document_type=doc_type,  # type: ignore
                    content=f"Content v{i + 1}",
                    metadata={},
                )

        # Run concurrent updates
        await asyncio.gather(*[save_doc(dt) for dt in doc_types])

        # Metadata should be valid JSON and consistent
        metadata = await storage_service.load_metadata("session-123")

        assert "artifacts" in metadata
        assert len(metadata["artifacts"]) == 3
        # Each artifact should have version 3 (3 saves each)
        for doc_type in doc_types:
            assert metadata["artifacts"][doc_type]["version"] == 3


# =============================================================================
# Invalid Document Type Tests
# =============================================================================

class TestInvalidDocumentType:
    """Tests for invalid document type handling."""

    @pytest.mark.asyncio
    async def test_save_invalid_document_type(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-16: Save with invalid type raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            await storage_service.save_artifact(
                session_id="session-123",
                stage="synthesis",
                document_type="invalid_type",  # type: ignore
                content="Test",
                metadata={},
            )

        assert "Invalid document_type" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_load_invalid_document_type(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC: Load with invalid type raises ValueError."""
        with pytest.raises(ValueError):
            await storage_service.load_artifact(
                session_id="session-123",
                document_type="invalid_type",  # type: ignore
            )

    @pytest.mark.asyncio
    async def test_save_artifact_with_custom_filename(
        self,
        storage_service: LocalFileStorageService,
        sample_content: str,
    ) -> None:
        """TC: Save artifact with custom filename in metadata uses that filename."""
        path = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="design",
            content=sample_content,
            metadata={"filename": "batch_00_jira"},
        )

        assert Path(path).exists()
        assert Path(path).name == "batch_00_jira.md"

    @pytest.mark.asyncio
    async def test_save_artifact_without_custom_filename_uses_document_type(
        self,
        storage_service: LocalFileStorageService,
        sample_content: str,
    ) -> None:
        """TC: Save artifact without custom filename falls back to document_type."""
        path = await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content=sample_content,
            metadata={},
        )

        assert Path(path).exists()
        assert Path(path).name == "qa_plan.md"

    @pytest.mark.asyncio
    async def test_save_multiple_artifacts_with_different_filenames_same_type(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC: Save multiple artifacts with different filenames but same document_type."""
        path1 = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="design",
            content="# Batch 0 Jira",
            metadata={"filename": "batch_00_jira"},
        )
        path2 = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="design",
            content="# Batch 0 GitHub",
            metadata={"filename": "batch_00_github"},
        )
        path3 = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="design",
            content="# Design Manifest",
            metadata={},
        )

        assert Path(path1).name == "batch_00_jira.md"
        assert Path(path2).name == "batch_00_github.md"
        assert Path(path3).name == "design.md"
        assert Path(path1).exists()
        assert Path(path2).exists()
        assert Path(path3).exists()


# =============================================================================
# Data Document Type Tests (JSON Support)
# =============================================================================

class TestDataDocumentType:
    """Tests for 'data' document type with JSON storage."""

    @pytest.mark.asyncio
    async def test_save_data_type_creates_json_file(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-01: Save data type creates .json file."""
        json_content = json.dumps({
            "tables": [
                {"name": "Users", "rows": 100},
                {"name": "Orders", "rows": 500}
            ]
        }, indent=2)

        path = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json_content,
            metadata={"source": "confluence_tables"},
        )

        assert Path(path).exists()
        assert Path(path).name == "data.json"
        assert Path(path).suffix == ".json"

    @pytest.mark.asyncio
    async def test_save_data_type_with_custom_filename(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-02: Save data type with custom filename creates named .json file."""
        json_content = json.dumps({"images": ["img1.png", "img2.png"]})

        path = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json_content,
            metadata={"filename": "batch_00_page123_images"},
        )

        assert Path(path).exists()
        assert Path(path).name == "batch_00_page123_images.json"

    @pytest.mark.asyncio
    async def test_load_data_type_returns_json_content(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-03: Load data type returns original JSON content."""
        original_json = json.dumps({
            "page_id": "123456",
            "tables": [{"header": ["col1", "col2"], "rows": [["a", "b"]]}]
        }, indent=2)

        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=original_json,
            metadata={},
        )

        loaded = await storage_service.load_artifact(
            session_id="session-123",
            document_type="data",
        )

        assert loaded == original_json
        # Verify it's valid JSON
        parsed = json.loads(loaded)
        assert parsed["page_id"] == "123456"

    @pytest.mark.asyncio
    async def test_data_type_exists_check(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-04: artifact_exists works for data type."""
        json_content = json.dumps({"test": "data"})

        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json_content,
            metadata={},
        )

        exists = await storage_service.artifact_exists(
            session_id="session-123",
            document_type="data",
        )

        assert exists is True

    @pytest.mark.asyncio
    async def test_delete_data_type_artifact(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-05: delete_artifact works for data type."""
        json_content = json.dumps({"test": "data"})

        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json_content,
            metadata={},
        )

        deleted = await storage_service.delete_artifact(
            session_id="session-123",
            document_type="data",
        )

        assert deleted is True
        exists = await storage_service.artifact_exists(
            session_id="session-123",
            document_type="data",
        )
        assert exists is False

    @pytest.mark.asyncio
    async def test_list_artifacts_includes_data_type(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-06: list_session_artifacts includes data type."""
        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="design",
            content="# Design",
            metadata={},
        )
        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json.dumps({"tables": []}),
            metadata={},
        )

        artifacts = await storage_service.list_session_artifacts("session-123")

        assert len(artifacts) == 2
        assert "design" in artifacts
        assert "data" in artifacts

    @pytest.mark.asyncio
    async def test_get_artifact_size_for_data_type(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-07: get_artifact_size works for data type."""
        json_content = json.dumps({"test": "data", "items": [1, 2, 3]})

        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json_content,
            metadata={},
        )

        size = await storage_service.get_artifact_size(
            session_id="session-123",
            document_type="data",
        )

        assert size > 0
        assert size == len(json_content.encode('utf-8'))

    @pytest.mark.asyncio
    async def test_multiple_data_artifacts_with_custom_filenames(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-08: Multiple data artifacts with custom filenames coexist."""
        tables_json = json.dumps({"tables": [{"name": "table1"}]})
        images_json = json.dumps({"images": ["img1.png"]})

        path1 = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=tables_json,
            metadata={"filename": "batch_00_page123_tables"},
        )
        path2 = await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=images_json,
            metadata={"filename": "batch_00_page123_images"},
        )

        assert Path(path1).name == "batch_00_page123_tables.json"
        assert Path(path2).name == "batch_00_page123_images.json"
        assert Path(path1).exists()
        assert Path(path2).exists()

        # Verify they contain different content
        async with __import__('aiofiles').open(path1, "r") as f:
            content1 = await f.read()
        async with __import__('aiofiles').open(path2, "r") as f:
            content2 = await f.read()

        assert "tables" in content1
        assert "images" in content2

    @pytest.mark.asyncio
    async def test_data_type_stream_loading(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-09: Streaming API works for data type."""
        json_content = json.dumps({
            "large_array": list(range(1000)),
            "metadata": {"count": 1000}
        }, indent=2)

        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json_content,
            metadata={},
        )

        chunks = []
        async for chunk in storage_service.load_artifact_stream(
            session_id="session-123",
            document_type="data",
            chunk_size=1024,
        ):
            chunks.append(chunk)

        loaded = "".join(chunks)
        assert loaded == json_content

    @pytest.mark.asyncio
    async def test_mixed_md_and_json_artifacts(
        self,
        storage_service: LocalFileStorageService,
    ) -> None:
        """TC-DATA-10: Markdown and JSON artifacts coexist in same session."""
        # Save markdown artifacts
        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="design",
            content="# Design Doc",
            metadata={},
        )
        await storage_service.save_artifact(
            session_id="session-123",
            stage="synthesis",
            document_type="qa_plan",
            content="# QA Plan",
            metadata={},
        )

        # Save JSON data artifacts
        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json.dumps({"type": "default_data"}),
            metadata={},
        )
        await storage_service.save_artifact(
            session_id="session-123",
            stage="gathering",
            document_type="data",
            content=json.dumps({"type": "custom_tables"}),
            metadata={"filename": "custom_tables"},
        )

        # Verify all artifacts exist
        session_dir = build_session_dir_path(
            storage_service.base_path, "session-123"
        )
        assert (session_dir / "design.md").exists()
        assert (session_dir / "qa_plan.md").exists()
        assert (session_dir / "data.json").exists()
        assert (session_dir / "custom_tables.json").exists()

        # List should include all document types
        artifacts = await storage_service.list_session_artifacts("session-123")
        assert "design" in artifacts
        assert "qa_plan" in artifacts
        assert "data" in artifacts
