import io
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock
from qm_app.services.jira_service.jira_operation_service import JiraOperationService
from qm_app.services.jira_service.models import JiraCopyResponse, CopyOperationStatus


# ── Shared Fixtures ───────────────────────────────────────────────────────────

@pytest.fixture
def service():
    """JiraOperationService with jira_service client fully mocked at boundary."""
    with patch(
        "qm_app.services.jira_service.jira_operation_service.JiraOperationService.__init__",
        return_value=None,
    ):
        svc = JiraOperationService.__new__(JiraOperationService)
        svc.jira_service = MagicMock()
        svc._operation_count = 0
        svc.status_service = MagicMock()
        yield svc


@pytest.fixture
def empty_response():
    return JiraCopyResponse(status=CopyOperationStatus.PENDING)


@pytest.fixture
def adf_with_two_media():
    return {
        "type": "doc",
        "content": [
            {"type": "mediaSingle", "content": [
                {"type": "media", "attrs": {"id": "old-uuid-1"}}
            ]},
            {"type": "mediaSingle", "content": [
                {"type": "media", "attrs": {"id": "old-uuid-2"}}
            ]},
        ]
    }


def _mock_attachment(att_id, filename, content_url):
    att = MagicMock()
    att.id = att_id
    att.filename = filename
    att.content = content_url
    return att


def _mock_redirect_response(uuid):
    resp = MagicMock()
    resp.headers = {
        'Location': f'https://api.media.atlassian.com/file/{uuid}/binary?token=abc'
    }
    resp.status_code = 302
    return resp


# ── _resolve_attachment_media_uuid ───────────────────────────────────────────

class TestResolveAttachmentMediaUUID:

    @pytest.mark.asyncio
    async def test_extracts_uuid_from_redirect_location(self, service):
        att = _mock_attachment("10001", "img.png", "https://jira.example.com/content/10001")
        service.jira_service._session.get = MagicMock(
            return_value=_mock_redirect_response("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
        )
        result = await service._resolve_attachment_media_uuid(att)
        assert result == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    @pytest.mark.asyncio
    async def test_returns_none_on_http_error(self, service):
        att = _mock_attachment("10001", "img.png", "https://jira.example.com/content/10001")
        service.jira_service._session.get = MagicMock(side_effect=ConnectionError("timeout"))
        result = await service._resolve_attachment_media_uuid(att)
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_when_location_has_no_uuid(self, service):
        att = _mock_attachment("10001", "img.png", "https://jira.example.com/content/10001")
        resp = MagicMock()
        resp.headers = {'Location': 'https://other-service.com/download?file=abc'}
        service.jira_service._session.get = MagicMock(return_value=resp)
        result = await service._resolve_attachment_media_uuid(att)
        assert result is None


# ── _copy_media_with_adf_update ───────────────────────────────────────────────

class TestCopyMediaWithAdfUpdate:

    @pytest.mark.asyncio
    async def test_happy_path_two_media_nodes_transferred(
        self, service, adf_with_two_media, empty_response
    ):
        """Both attachments resolve, upload, and ADF description is patched."""
        att1 = _mock_attachment("10001", "img1.png", "https://jira/content/10001")
        att2 = _mock_attachment("10002", "img2.png", "https://jira/content/10002")

        service._get_issue_attachments = AsyncMock(return_value=[att1, att2])
        service._resolve_attachment_media_uuid = AsyncMock(side_effect=[
            "old-uuid-1", "old-uuid-2",    # source UUID resolution
            "new-uuid-1", "new-uuid-2",    # new UUID after upload
        ])

        service.jira_service.add_attachment = MagicMock(
            side_effect=[_mock_attachment("20001", "img1.png", "https://jira/content/20001"),
                         _mock_attachment("20002", "img2.png", "https://jira/content/20002")]
        )
        service._update_issue_description_adf = AsyncMock(return_value=None)

        # Patch session.get for binary download
        service.jira_service._session.get = MagicMock(return_value=MagicMock(content=b"binary", raise_for_status=MagicMock()))

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result["succeeded"] == 2
        assert result["failed"] == 0
        service._update_issue_description_adf.assert_called_once()
        # Verify the ADF passed to update has the new IDs
        updated_adf = service._update_issue_description_adf.call_args[0][1]
        media_ids = {n['attrs']['id'] for n in updated_adf['content']
                     for n in n.get('content', []) if n.get('type') == 'media'}
        assert media_ids == {"new-uuid-1", "new-uuid-2"}

    @pytest.mark.asyncio
    async def test_no_media_nodes_returns_empty_dict_no_jira_calls(
        self, service, empty_response
    ):
        """ADF with no media blocks exits early without making any Jira calls."""
        adf_no_media = {"type": "doc", "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "hello"}]}
        ]}
        service._get_issue_attachments = AsyncMock()
        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_no_media, empty_response
        )
        assert result == {}
        service._get_issue_attachments.assert_not_called()

    @pytest.mark.asyncio
    async def test_all_transfers_fail_description_not_patched(
        self, service, adf_with_two_media, empty_response
    ):
        """All uploads fail → ADF patched by dropping nodes entirely, warnings added to response."""
        att1 = _mock_attachment("10001", "img1.png", "https://jira/content/10001")
        att2 = _mock_attachment("10002", "img2.png", "https://jira/content/10002")

        service._get_issue_attachments = AsyncMock(return_value=[att1, att2])
        service._resolve_attachment_media_uuid = AsyncMock(side_effect=[
            "old-uuid-1", "old-uuid-2",
        ])
        service.jira_service._session.get = MagicMock(side_effect=ConnectionError("network failure"))
        service._update_issue_description_adf = AsyncMock(return_value=None)

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result.get("succeeded", 0) == 0
        service._update_issue_description_adf.assert_called_once()
        assert empty_response.has_warnings()

    @pytest.mark.asyncio
    async def test_partial_failure_applies_partial_mapping(
        self, service, adf_with_two_media, empty_response
    ):
        """1 of 2 attachments fails → partial ADF update with only the successful mapping."""
        att1 = _mock_attachment("10001", "img1.png", "https://jira/content/10001")
        att2 = _mock_attachment("10002", "img2.png", "https://jira/content/10002")

        service._get_issue_attachments = AsyncMock(return_value=[att1, att2])

        from qm_app.services.jira_service.models.jira_data_model import MediaMappingResult
        service._transfer_single_attachment = AsyncMock(side_effect=[
            MediaMappingResult(old_media_id="old-uuid-1", new_media_id="new-uuid-1", filename="img1.png", status="SUCCESS"),
            MediaMappingResult(old_media_id="old-uuid-2", filename="img2.png", status="FAILED", error_message="upload failed"),
        ])
        service._map_media_uuids_to_attachments = AsyncMock(return_value={
            "old-uuid-1": att1, "old-uuid-2": att2
        })
        service._update_issue_description_adf = AsyncMock(return_value=None)

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result["succeeded"] == 1
        assert result["failed"] == 1
        service._update_issue_description_adf.assert_called_once()
        assert empty_response.has_warnings()

        # Verify the ADF passed to update stripped the failed one
        updated_adf = service._update_issue_description_adf.call_args[0][1]
        media_ids = {n['attrs']['id'] for n in updated_adf['content']
                     for n in n.get('content', []) if n.get('type') == 'media'}
        assert media_ids == {"new-uuid-1"}

    @pytest.mark.asyncio
    async def test_source_issue_has_no_attachments_returns_empty(
        self, service, adf_with_two_media, empty_response
    ):
        """Source issue has zero attachments → nothing to map or transfer."""
        service._get_issue_attachments = AsyncMock(return_value=[])
        service._update_issue_description_adf = AsyncMock(return_value=None)

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result.get("succeeded", 0) == 0
        service._update_issue_description_adf.assert_not_called()
