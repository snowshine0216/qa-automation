import pytest

from pathlib import Path
from qm_app.services.qa_service.qa_plan_service.config import LocalStorageConfig
from qm_app.services.qa_service.qa_plan_service.storage import LocalFileStorageService


@pytest.fixture
def local_storage_config(tmp_path: Path) -> LocalStorageConfig:
    return LocalStorageConfig(base_path=str(tmp_path))


@pytest.fixture
def storage_service(local_storage_config: LocalStorageConfig) -> LocalFileStorageService:
    return LocalFileStorageService(local_storage_config)


class TestVagueMatching:

    @pytest.mark.asyncio
    async def test_artifact_exists_vague_match(self, storage_service: LocalFileStorageService):
        """Test that artifact_exists returns True if a file contains the document_type in its name."""
        # Create a file with a prefix using save_artifact with custom filename
        await storage_service.save_artifact(
            session_id="session-vague",
            stage="test",
            document_type="qa_plan",
            content="Content",
            metadata={"filename": "123_qa_plan"}  # This will become 123_qa_plan.md
        )

        # Check exists using just "qa_plan"
        exists = await storage_service.artifact_exists(
            session_id="session-vague",
            document_type="qa_plan"
        )
        assert exists is True

    @pytest.mark.asyncio
    async def test_load_artifact_vague_match(self, storage_service: LocalFileStorageService):
        """Test that load_artifact finds and loads file with vague match."""
        content = "Unique Content for Vague Match"
        await storage_service.save_artifact(
            session_id="session-vague-load",
            stage="test",
            document_type="qa_plan",
            content=content,
            metadata={"filename": "prefix_qa_plan"}
        )

        loaded = await storage_service.load_artifact(
            session_id="session-vague-load",
            document_type="qa_plan"
        )
        assert loaded == content

    @pytest.mark.asyncio
    async def test_exact_match_priority(self, storage_service: LocalFileStorageService):
        """Test that exact match is preferred over vague match."""
        # Save exact match
        await storage_service.save_artifact(
            session_id="session-priority",
            stage="test",
            document_type="qa_plan",
            content="Exact Content",
            metadata={}  # default filename is qa_plan.md
        )

        # Save vague match
        await storage_service.save_artifact(
            session_id="session-priority",
            stage="test",
            document_type="qa_plan",
            content="Vague Content",
            metadata={"filename": "vague_qa_plan"}
        )

        loaded = await storage_service.load_artifact(
            session_id="session-priority",
            document_type="qa_plan"
        )
        assert loaded == "Exact Content"

    @pytest.mark.asyncio
    async def test_load_artifact_stream_vague_match(self, storage_service: LocalFileStorageService):
        """Test streaming load with vague match."""
        content = "Stream Vague Content"
        await storage_service.save_artifact(
            session_id="session-stream",
            stage="test",
            document_type="qa_plan",
            content=content,
            metadata={"filename": "stream_qa_plan"}
        )

        chunks = []
        async for chunk in storage_service.load_artifact_stream(
            session_id="session-stream",
            document_type="qa_plan"
        ):
            chunks.append(chunk)

        assert "".join(chunks) == content

    @pytest.mark.asyncio
    async def test_delete_artifact_vague_match(self, storage_service: LocalFileStorageService):
        """Test delete artifact works with vague match."""
        await storage_service.save_artifact(
            session_id="session-del",
            stage="test",
            document_type="qa_plan",
            content="To delete",
            metadata={"filename": "delete_qa_plan"}
        )

        deleted = await storage_service.delete_artifact(
            session_id="session-del",
            document_type="qa_plan"
        )
        assert deleted is True

        exists = await storage_service.artifact_exists(
            session_id="session-del",
            document_type="qa_plan"
        )
        assert exists is False

    @pytest.mark.asyncio
    async def test_get_artifact_size_vague_match(self, storage_service: LocalFileStorageService):
        """Test get size works with vague match."""
        content = "12345"
        await storage_service.save_artifact(
            session_id="session-size",
            stage="test",
            document_type="qa_plan",
            content=content,
            metadata={"filename": "size_qa_plan"}
        )

        size = await storage_service.get_artifact_size(
            session_id="session-size",
            document_type="qa_plan"
        )
        assert size == 5

    @pytest.mark.asyncio
    async def test_vague_match_fails_if_no_match(self, storage_service: LocalFileStorageService):
        """Test failure when no file matches."""
        await storage_service.save_artifact(
            session_id="session-fail",
            stage="test",
            document_type="qa_plan",  # This creates qa_plan.md
            content="content",
            metadata={}
        )

        # Searching for 'design' should fail even if 'qa_plan' exists
        exists = await storage_service.artifact_exists(
            session_id="session-fail",
            document_type="design"
        )
        assert exists is False
